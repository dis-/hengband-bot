"""Serialized input execution at Hengband's blocking Term-read boundary."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Iterable, Mapping, Sequence
import copy
import unicodedata
import re
import time
import uuid
from collections import deque

from hengbot.control_client import KeyPostOutcome, KeyPostStatus, raw_keys_to_macro_notation
from hengbot.model import STORE_FULL_SALE_MESSAGES, TVAL_STAFF


class ScreenKind(str, Enum):
    COMMAND = "command"
    STORE = "store"
    BUILDING = "building"
    ITEM_SOURCE = "item-source"
    ITEM_TARGET = "item-target"
    DIRECTION = "direction"
    MORE = "more"
    CONFIRM = "confirm"
    QUANTITY = "quantity"
    KNOWLEDGE = "knowledge"
    LOOK = "look"
    FILE_VIEWER = "file-viewer"
    IDENTIFY_VIEWER_PAGE = "identify-viewer-page"
    IDENTIFY_VIEWER_FINAL = "identify-viewer-final"
    SELF_KNOWLEDGE_PAGE = "self-knowledge-page"
    SELF_KNOWLEDGE_FINAL = "self-knowledge-final"
    CHARACTER = "character"
    FILE_NAME = "file-name"
    LEVEL_UP_STAT = "level-up-stat"
    DUNGEON_CHOICE = "dungeon-choice"
    PREF_COMMAND = "pref-command"
    GENOCIDE_SYMBOL = "genocide-symbol"
    DEATH = "death"
    UNKNOWN = "unknown"


PREF_COMMAND_PROMPTS = ("設定変更コマンド: ", "Pref: ")
# spell-kind/spells-genocide.cpp symbol_genocide: input_command (command_char)
# at row zero.  player/patron.cpp REW_GENOCIDE raises it unannounced at a
# level-up (the Chaos Warrior's patron reward, n1-a life-547 Lv22).
GENOCIDE_SYMBOL_PROMPTS = ("どの種類(文字)のモンスターを抹殺しますか:",
                           "Choose a monster race (by symbol) to genocide:")
# The game loops on Escape at this prompt (input_command returns nullopt and
# symbol_genocide asks again), so a character must close it.  The bot has no
# genocide target rule (the scroll is ``use: false``), so it answers with a
# symbol no monster race has (lib/edit/MonraceDefinitions.jsonc): nothing
# matches, nothing is deleted, and a patron's genocide (player_cast=false)
# costs no HP and no virtue.
GENOCIDE_NO_TARGET_SYMBOL = " "


class ExecutorState(str, Enum):
    READY = "ready"
    AWAITING_KEYS_ACK = "awaiting-keys-ack"
    AWAITING_WM_FENCE = "awaiting-wm-fence"
    AWAITING_SCREEN = "awaiting-screen"
    AWAITING_STATE = "awaiting-state"
    CONTINUATION = "continuation"
    TERMINAL = "terminal"


class Transport(str, Enum):
    TCP = "tcp"
    WM = "wm"


@dataclass(frozen=True)
class ScreenMatch:
    kind: ScreenKind
    feature: str
    row: int | None = None
    column: int | None = None


def _cell_width(text: str) -> int:
    """Match bot-screen.cpp:67-73: wide/full-width UTF-8 glyphs use 2 cells."""
    return sum(2 if unicodedata.east_asian_width(ch) in {"W", "F"} else 1 for ch in text)


def _suffix_match(row: str, suffixes: Sequence[str]) -> tuple[str, int] | None:
    for suffix in suffixes:
        if row.endswith(suffix):
            return suffix, _cell_width(row[:-len(suffix)])
    return None


def _char_at_cell(row: str, column: int) -> str | None:
    cell = 0
    for char in row:
        if cell == column:
            return char
        cell += _cell_width(char)
        if cell > column:
            return None
    return None


def _text_at_cell(row: str, column: int) -> str:
    """Slice at a display column, rejecting the interior of a wide glyph."""
    cell = 0
    for index, char in enumerate(row):
        if cell == column:
            return row[index:]
        cell += _cell_width(char)
        if cell > column:
            return ""
    return ""


_LEVEL_UP_ROW = re.compile(
    r"^.*?([a-f])\)\s+[^()]+\s*\([^()]+?\s+(18/\d+|\d+)\)\s*$"
)


def _level_up_stat_choice(lines: Sequence[str]) -> str | None:
    """Return the visible Str/Con/Dex minimum, in that tie-break order."""
    values: dict[str, tuple[int, int]] = {}
    option_rows: list[int] = []
    for row, line in enumerate(lines):
        match = _LEVEL_UP_ROW.match(line.rstrip())
        if match is None:
            continue
        option_rows.append(row)
        shown = match.group(2)
        if "/" in shown:
            base, bonus = shown.split("/", 1)
            values[match.group(1)] = (int(base), int(bonus))
        else:
            values[match.group(1)] = (int(shown), 0)
    if set(values) != set("abcdef"):
        return None
    first_option = min(option_rows)
    if not any(
        line.rstrip().endswith(("?", "？"))
        or "Which stat do you want to raise?" in line
        for line in lines[:first_option]
    ):
        return None
    return min(("a", "e", "d"), key=values.__getitem__)


def _state_player_matches_cursor(
        state: Mapping[str, object] | None, cursor_x: int, cursor_y: int) -> bool | None:
    """Validate that state contains a player, without assuming a panel origin.

    ``cursor.cpp`` projects dungeon coordinates through the current panel and
    ``verify_panel``/``center_player`` may change that panel at any command
    boundary.  The hidden cursor and rendered ``@`` are therefore the measured,
    panel-independent evidence; state coordinates are useful only for optional
    neighbourhood corroboration when panel bounds are eventually exported.
    """
    if not isinstance(state, Mapping):
        return None
    player = state.get("player")
    if not isinstance(player, Mapping):
        return None
    y, x = player.get("y"), player.get("x")
    if not isinstance(y, int) or not isinstance(x, int):
        return None
    return None


# inventory/player-inventory.cpp:124-151 (py_pickup_multiple_items) asks once
# per pickable pile item through choose_item(..., USE_FLOOR, ...), and
# floor-item-getter.cpp:428-461 renders that floor-only chooser on row zero as
# "(床上:<labels> ESC) どれを拾いますか？" / "(Floor: <labels> ESC) Get which item?".
# The "(床上:"/"(Floor:" head keeps the Home's "Get which item?" (a store
# prompt with its own "(Items"/"(アイテム:" head) out of this template.
FLOOR_PICKUP_PROMPT_PATTERN = (
    r"\((?:床上|Floor):.* ESC\) (?:どれを拾いますか？|Get which item\?)"
)


# spell-kind/spells-world.cpp choose_dungeon(_("に帰還", "recall")): the
# format "どのダンジョン{}しますか:" / "Which dungeon do you {}?: ".
BUILDING_ENCHANT_PROMPTS = ("どのアイテムを改良しますか？", "Improve which item?")
RECALL_DUNGEON_PROMPTS = ("どのダンジョンに帰還しますか:", "Which dungeon do you recall?:")
# view/display-self-info.cpp display_self_info: the heading and the closing prompt.
SELF_KNOWLEDGE_HEADINGS = ("あなたの状態:", "Your Attributes:")
SELF_KNOWLEDGE_CLOSE_PROMPTS = ("[何かキーを押すとゲームに戻ります]", "[Press any key to continue]")
# cmd-item/cmd-equipment.cpp do_cmd_wield: the second chooser of a wield.  A
# ring with both ring slots filled asks "Replace which ring? " instead of the
# hand question (n1-c life-160); both take the same equipment labels and
# '(' / ')' (floor-item-getter.cpp, select_ring_slot).  Row 0 is compared
# right-stripped, so the English trailing space is dropped here.
WIELD_SLOT_PROMPTS = ("どちらの手に装備しますか?", "どちらの指輪と取り替えますか?", "Replace which ring?")
# A recall read whose destination chooser had no owned, listed answer: the
# executor cancels the chooser with ESC and stops under this name (D22).
RECALL_DESTINATION_UNCHOSEN = "failed:recall-destination-unchosen"


def recall_destination_listed(lines: Sequence[object], letter: str) -> bool:
    """Whether choose_dungeon lists ``letter`` ("      a) ..." rows).

    recall_player prints the rows with prt(row, 2 + i, 14): the side panel
    (race, title, level...) stays in cells 0-13 left of each row (D26).
    """
    return re.fullmatch(r"[a-z]", letter) is not None and any(
        _text_at_cell(str(row), 14).startswith(f"      {letter}) ")
        for row in list(lines)[2:])


def classify_screen(screen: Mapping[str, object], state: Mapping[str, object] | None = None) -> ScreenMatch:
    """Pure, conservative classifier for source-derived main-term templates."""
    raw = screen.get("lines")
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return ScreenMatch(ScreenKind.UNKNOWN, "missing-lines")
    lines = [str(line).rstrip() for line in raw]
    if not lines:
        return ScreenMatch(ScreenKind.UNKNOWN, "empty-screen")
    row0 = lines[0]
    prompt0 = row0.lstrip()
    prompt_column = _cell_width(row0) - _cell_width(prompt0)

    # player/player-status.cpp:2841-2870. This modal cannot be dismissed with
    # Escape: it requires one of the six visible rows and then confirmation.
    level_up_choice = _level_up_stat_choice(lines)
    if level_up_choice is not None:
        return ScreenMatch(ScreenKind.LEVEL_UP_STAT, level_up_choice)

    # player/player-damage.cpp:471,503; core/game-closer.cpp:53.
    terminal = ("You die.", "You are broken.", "Stand by for later score registration?",
                "あなたは死にました。", "あなたは壊れました。",
                "後でスコアを登録するために待機しますか？")
    for y, line in enumerate(lines):
        for literal in terminal:
            if literal in line:
                return ScreenMatch(ScreenKind.DEATH, literal, y, _cell_width(line[:line.index(literal)]))
    # player/player-damage.cpp:456: after death_save() the death chain asks
    # input_check_strict("Dump the screen? ") at row zero (asking-player.cpp
    # prt(buf, 0, 0)) before "You die."; the prompt is printed nowhere else.
    if row0 in ("画面を保存しますか？[y/n]", "Dump the screen? [y/n]"):
        return ScreenMatch(ScreenKind.DEATH, row0, 0, 0)

    # cmd-visual/cmd-draw.cpp:146 keeps an 80x24
    # TermCenteredOffsetSetter active around input_status_command().  Its
    # input_string (line 112) and file_character overwrite input_check
    # therefore render logical row zero at the centered physical origin.
    # Require the complete character footer before interpreting that row: an
    # unrelated centered yes/no question is not an owned dump confirmation.
    width, height = screen.get("width"), screen.get("height")
    character_footers = (
        "['c' to change name, 'f' to file, 'h' to change mode, or ESC]",
        "['c'で名前変更, 'f'でファイルへ書出, 'h'でモード変更, ESCで終了]",
    )
    if isinstance(width, int) and isinstance(height, int) \
            and width >= 80 and height >= 24:
        cox, coy = (width - 80) // 2, (height - 24) // 2
        footer_y = coy + 23
        centered_character = footer_y < len(lines) and \
            lines[footer_y][cox:].strip() in character_footers
        if centered_character and coy < len(lines):
            prompt = lines[coy][cox:].rstrip()
            # file_character's msg_erase waits at logical row zero while the
            # character footer remains visible. Keep its exit continuation
            # until the executor has dismissed this message page.
            found = _suffix_match(prompt, ("-more-", "-続く-"))
            if found:
                return ScreenMatch(ScreenKind.MORE, found[0], coy, cox + found[1])
            if prompt.startswith(("ファイル名: ", "File name: ")):
                return ScreenMatch(ScreenKind.FILE_NAME, prompt, coy, cox)
            if re.fullmatch(
                    r"(?:現存するファイル .+ に上書きしますか\? \[y/n\]|"
                    r"Replace existing file .+\? \[y/n\])", prompt):
                return ScreenMatch(ScreenKind.CONFIRM, prompt, coy, cox)
            if _suffix_match(prompt, ("[Y/n]", "[y/n]", "[(O)k/(C)ancel]")):
                return ScreenMatch(
                    ScreenKind.UNKNOWN, "unrecognized-centered-character-confirm",
                    coy, cox)
        if centered_character and row0.startswith(("ファイル名: ", "File name: ")):
            return ScreenMatch(ScreenKind.CHARACTER, lines[footer_y][cox:].strip(),
                               footer_y, cox + 2)

    # unverified-live: market/building-service.cpp:89-90,109,127,141,144 and
    # cmd-building/cmd-building.cpp:342: logical 80x24 is centered both ways.
    if isinstance(width, int) and isinstance(height, int) and width >= 80 and height >= 24:
        ox, oy = (width - 80) // 2, (height - 24) // 2
        # The building's header (row 2) is the menu's mark, but choose_item's
        # list overlays it: view/display-inventory.cpp:86,122-124 prints item j
        # at row j + 1 and clears row j + 1 after the last one (from column
        # col - 2, col 0 for a long name).  A one-item list is row 1 and a
        # blank row 2, so under the enchant prompt that listed row stands in.
        enchant_listing = oy + 1 < len(lines) and \
            _text_at_cell(lines[oy], ox).rstrip().endswith(BUILDING_ENCHANT_PROMPTS) \
            and re.match(r" *[a-z]\) ", lines[oy + 1][ox:]) is not None
        if oy + 23 < len(lines) and lines[oy + 23][ox:].startswith((
                " ESC) Exit building", " ESC) 建物を出る")) \
                and (lines[oy + 2][ox:].strip() or enchant_listing) \
                and any(") " in lines[y][ox:] for y in range(oy + 19, oy + 23)):
            # The building's centered offset remains active in exchange_cash
            # and input_check_strict (cmd-building.cpp:342-389). Its menu stays
            # visible under both the question and msg_erase's MORE wait.
            prompt = _text_at_cell(lines[oy], ox).rstrip()
            found = _suffix_match(prompt, ("-more-", "-続く-"))
            if found:
                return ScreenMatch(ScreenKind.MORE, found[0], oy, ox + found[1])
            found = _suffix_match(prompt, ("[Y/n]", "[y/n]", "[(O)k/(C)ancel]"))
            if found:
                return ScreenMatch(ScreenKind.CONFIRM, prompt, oy, ox + found[1])
            # market/building-enchanter.cpp: choose_item over the kept menu.
            if prompt.endswith(BUILDING_ENCHANT_PROMPTS):
                return ScreenMatch(ScreenKind.ITEM_SOURCE, prompt, oy, ox)
            return ScreenMatch(ScreenKind.BUILDING, "complete-building-menu", oy + 23, ox)

    # view/display-messages.cpp:185-207 (row zero only).
    found = _suffix_match(row0, ("-more-", "-続く-"))
    if found:
        return ScreenMatch(ScreenKind.MORE, found[0], 0, found[1])
    # core/asking-player.cpp:225-255.
    found = _suffix_match(row0, ("[Y/n]", "[y/n]", "[(O)k/(C)ancel]"))
    if found:
        return ScreenMatch(ScreenKind.CONFIRM, row0, 0, found[1])
    # cmd-visual/cmd-draw.cpp:112 calls input_string("ファイル名: ", "File name: "),
    # which core/asking-player.cpp:182-188 renders with the default on row zero.
    if row0.startswith(("ファイル名: ", "File name: ")):
        return ScreenMatch(ScreenKind.FILE_NAME, row0, 0, 0)
    # cmd-io/cmd-dump.cpp do_cmd_pref: input_string("設定変更コマンド: ", "Pref: ", 80), rendered
    # on row zero with its empty default (core/asking-player.cpp:182-188).
    if row0.startswith(PREF_COMMAND_PROMPTS) or row0.rstrip() in (
            prompt.rstrip() for prompt in PREF_COMMAND_PROMPTS):
        return ScreenMatch(ScreenKind.PREF_COMMAND, row0, 0, 0)
    # core/asking-player.cpp:343-351. The editable default follows the colon.
    if re.search(r"(?:Quantity \(1-|いくつですか \(1-)\d+\):(?: .*)?$", row0) or \
            re.search(r"^(?:Rest|休憩) \(0-9999, .+\):(?: .*)?$", row0):
        return ScreenMatch(ScreenKind.QUANTITY, prompt0, 0, prompt_column)
    # target/target-getter.cpp:56-61,118-120,get_rep_dir (open/disarm).
    direction_prompts = ("Direction (Escape to cancel)?", "方向 (ESCで中断)?",
        "Direction ('.' at feet, Escape to cancel)?", "方向 ('.'足元, ESCで中断)?",
        "Direction ('5' for target, '*' to re-target, Escape to cancel)?",
        "Direction ('*' to choose a target, Escape to cancel)?",
        "方向 ('5'でターゲットへ, '*'でターゲット再選択, ESCで中断)?",
        "方向 ('*'でターゲット選択, ESCで中断)?")
    if row0 in direction_prompts:
        return ScreenMatch(ScreenKind.DIRECTION, row0, 0, 0)
    # inventory/floor-item-getter.cpp:460-461; spells-perception.cpp:125;
    # store/store.cpp:185. Require the exact prompt suffix, not history text.
    source_prompts = ("Read which scroll?", "Use which staff?", "Zap which rod?",
                      "どの巻物を読みますか?", "どの杖を使いますか?", "どのロッドを振りますか?",
                      # Recorded live30 quaff and cap-13/15/31 Home prompts.
                      "どの薬を飲みますか?", "どれを装備しますか?",
                      "どれを装備からはずしますか?", "どのアイテムを置きますか?")
    if any(row0.endswith(prompt) for prompt in source_prompts):
        return ScreenMatch(ScreenKind.ITEM_SOURCE, row0, 0, 0)
    # spell-kind/spells-world.cpp choose_dungeon (recall_player on the
    # surface): the prompt is prt() at row zero above the entered-dungeon
    # rows "      a) ...".  input_kind command_char.
    if row0.startswith(RECALL_DUNGEON_PROMPTS):
        return ScreenMatch(ScreenKind.DUNGEON_CHOICE, row0, 0, 0)
    if row0 in GENOCIDE_SYMBOL_PROMPTS:
        return ScreenMatch(ScreenKind.GENOCIDE_SYMBOL, row0, 0, 0)
    # cap-16/57/59: choosing a ring opens a separate hand chooser; with both
    # ring slots filled it is the replace-ring chooser (n1-c life-160).
    if row0.endswith(WIELD_SLOT_PROMPTS):
        return ScreenMatch(ScreenKind.ITEM_TARGET, row0, 0, 0)
    if re.fullmatch(FLOOR_PICKUP_PROMPT_PATTERN, row0):
        return ScreenMatch(ScreenKind.ITEM_SOURCE, row0, 0, 0)
    if row0.endswith(("Enchant which item?", "どのアイテムを強化しますか?")):
        return ScreenMatch(ScreenKind.ITEM_SOURCE, row0, 0, 0)
    if row0.endswith(("Identify which item?", "どのアイテムを鑑定しますか?",
                      "*Identify* which item?", "どのアイテムを*鑑定*しますか?")):
        return ScreenMatch(ScreenKind.ITEM_TARGET, row0, 0, 0)
    if prompt0.startswith("(Items ") and "ESC to exit)" in prompt0:
        return ScreenMatch(ScreenKind.ITEM_SOURCE, prompt0, 0, prompt_column)
    # store/store.cpp:181-185. Japanese selects either 商品 or アイテム.
    if re.match(r"^\((?:商品|アイテム):.-., ESCで中断\) ", prompt0):
        return ScreenMatch(ScreenKind.ITEM_SOURCE, prompt0, 0, prompt_column)

    # view/display-self-info.cpp display_self_info (player-info/self-info.cpp
    # self_knowledge: the Potions of Self Knowledge and *Enlightenment*, the
    # Self Knowledge spells).  screen_save, then prt() of the heading at row 1,
    # x=15 (its literal leads with 8 spaces in Japanese, 5 in English), 20
    # entries a page with "-- more --" at x=15, and the closing prompt at x=13;
    # both are input_key_with_context(InputKind::ANY_KEY).
    if len(lines) > 1 and _text_at_cell(lines[1], 15).strip() in SELF_KNOWLEDGE_HEADINGS:
        for y, line in enumerate(lines[2:], start=2):
            text = _text_at_cell(line, 15)
            if text.startswith(("-- more --", "-- 続く --")):
                return ScreenMatch(ScreenKind.SELF_KNOWLEDGE_PAGE, text, y, 15)
            text = _text_at_cell(line, 13)
            if text.startswith(SELF_KNOWLEDGE_CLOSE_PROMPTS):
                return ScreenMatch(ScreenKind.SELF_KNOWLEDGE_FINAL, text, y, 13)
        return ScreenMatch(ScreenKind.UNKNOWN, "incomplete-self-knowledge-viewer")

    # perception/identification.cpp:762-799. prt() starts at x=15 and the
    # heading literal itself begins with five spaces, so its text starts at 20.
    attr_rows = [(y, line) for y, line in enumerate(lines)
                 if _text_at_cell(line, 20).startswith(("Item Attributes:", "アイテムの能力:"))]
    if attr_rows:
        for y, line in enumerate(lines):
            text = _text_at_cell(line, 15)
            if text.startswith(("-- more --", "-- 続く --")):
                return ScreenMatch(ScreenKind.IDENTIFY_VIEWER_PAGE, text, y, 15)
            if text.startswith(("[Press any key to continue]", "[何かキーを押すとゲームに戻ります]")):
                return ScreenMatch(ScreenKind.IDENTIFY_VIEWER_FINAL, text, y, 15)
        return ScreenMatch(ScreenKind.UNKNOWN, "incomplete-identify-viewer")

    # cmd-knowledge.cpp:32 centers the 80x24 logical term in both directions;
    # literals remain at logical rows 3, 20 and 21 (lines 36, 63, 66).
    width, height = screen.get("width"), screen.get("height")
    if isinstance(width, int) and isinstance(height, int) and width >= 80 and height >= 24:
        kox, koy = (width - 80) // 2, (height - 24) // 2
        if koy + 21 < len(lines) \
                and lines[koy + 3][kox:].startswith(("Display current knowledge", "現在の知識を確認する")) \
                and lines[koy + 20][kox:].startswith(("Command:", "コマンド:")) \
                and lines[koy + 21][kox:].startswith((" ESC) Exit menu", " ESC) 抜ける")):
            return ScreenMatch(ScreenKind.KNOWLEDGE, lines[koy + 3][kox:].strip(), koy + 3, kox)
    # core/show-file.cpp:300-321 and knowledge/knowledge-self.cpp:201-205.
    # FileDisplayer installs TermCenteredOffsetSetter(MAIN_TERM_MIN_COLS, nullopt)
    # at show-file.cpp:131-135. z-term.cpp:85-90 therefore shifts logical
    # column zero by (physical width - 80) // 2 and leaves rows unshifted.
    viewer_footers = ("[Press ESC to exit.]",
        "[Press Return, Space, -, =, /, |, or ESC to exit.]",
        "[キー:(?)ヘルプ (ESC)終了]",
        "[キー:(RET/スペース)↑ (-)↓ (?)ヘルプ (ESC)終了]",
        "[キー:(RET/スペース)↓ (-)↑ (?)ヘルプ (ESC)終了]")
    if isinstance(width, int) and width >= 80 and lines:
        viewer_x = (width - 80) // 2
        viewer_title = lines[0][viewer_x:].rstrip()
        viewer_footer = lines[-1][viewer_x:].rstrip()
        # show-file.cpp:300-307 builds these title shapes. knowledge-self.cpp:
        # 201-205 supplies the exact bilingual Home caption.
        english_home_title = re.fullmatch(
            r"\[[^,\[\]]+, Home Inventory, Line \d+/\d+\]", viewer_title)
        japanese_home_title = re.fullmatch(
            r"\[[^,\[\]]+, 我が家のアイテム, \d+/\d+\]", viewer_title)
        # knowledge-experiences.cpp:192 supplies the skill list caption (~f).
        skill_title = re.fullmatch(
            r"\[[^,\[\]]+, (?:Miscellaneous Proficiency, Line |技能の経験値, )\d+/\d+\]",
            viewer_title)
        source_title = re.fullmatch(
            r"\[[^\[\]]+, (?:Line )?\d+/\d+\]", viewer_title)
        if source_title and viewer_footer in viewer_footers:
            feature = ("home-inventory" if english_home_title or japanese_home_title
                       else "skill-proficiency" if skill_title
                       else viewer_title)
            return ScreenMatch(ScreenKind.FILE_VIEWER, feature, 0, viewer_x)

    # At an actual 80-column term the source-derived offset is zero.
    title = width == 80 and row0.startswith("[") and row0.endswith("]") and (
        ", Line " in row0 or ("/" in row0 and "Line" not in row0))
    if title and lines[-1] in viewer_footers:
        feature = (
            "home-inventory" if ("Home Inventory" in row0 or "我が家のアイテム" in row0)
            else "skill-proficiency"
            if ("Miscellaneous Proficiency" in row0 or "技能の経験値" in row0)
            else row0
        )
        return ScreenMatch(ScreenKind.FILE_VIEWER, feature, 0, 0)
    # cmd-visual/cmd-draw.cpp:143.
    character_footers = ("['c' to change name, 'f' to file, 'h' to change mode, or ESC]",
        "['c'で名前変更, 'f'でファイルへ書出, 'h'でモード変更, ESCで終了]")
    for y, line in enumerate(lines):
        if line.strip() in character_footers:
            return ScreenMatch(ScreenKind.CHARACTER, line.strip(), y,
                               _cell_width(line) - _cell_width(line.lstrip()))
    # target/target-setter.cpp:196-198,434; target-describer.cpp:183,226;
    # the free mode's guide, target-setter.cpp:470.
    if any(template in row0 for template in (
            "q,t,p,o,+,-,<dir>", "q,p,o,+,-,<dir>", "q,t,p,m,+,-,<dir>",
            "q止 t決 p自 o現 +次 -前", "q止 p自 o現 +次 -前", "q止 t決 p自 m近 +次 -前",
            "[q止 p自 o現 +次 -前 g移]")):
        return ScreenMatch(ScreenKind.LOOK, row0, 0, 0)

    # unverified-live: store/cmd-store.cpp:58-60,123-151; z-term.cpp:89-103.
    # Stores use a
    # centered logical width of 80, full physical height, and height-derived
    # xtra_stock. Several commands intentionally share each physical row.
    if isinstance(width, int) and isinstance(height, int) and width >= 80 and height >= 24:
        menu_y = 20 + min(40, height - 24)
        offset_x = (width - 80) // 2
        command = _text_at_cell(lines[menu_y], offset_x) if menu_y < len(lines) else ""
        exit_row = _text_at_cell(lines[menu_y + 1], offset_x) if menu_y + 1 < len(lines) else ""
        actions = "\n".join(_text_at_cell(line, offset_x) for line in lines[menu_y:min(len(lines), menu_y + 4)])
        complete = command.startswith(("You may:", "コマンド:")) and exit_row.startswith((
            " ESC) Exit from Building.", " ESC) 建物から出る"))
    else:
        menu_y, offset_x, actions, complete = 0, 0, "", False
    if complete:
        # Recorded cap-11/13/15/16/31 and live35 put the active item input
        # cursor on row zero while retaining the store footer underneath.
        # A footer alone is therefore insufficient for command admission.
        cursor = screen.get("cursor")
        if isinstance(cursor, Mapping) and cursor.get("visible") is True \
                and cursor.get("y") == 0:
            return ScreenMatch(ScreenKind.UNKNOWN, "unrecognized-store-input", 0,
                               cursor.get("x"))
        if any(value in actions for value in ("p) Purchase an item.", "s) Sell an item.",
                "g) Get an item.", "d) Drop an item.", "p) 商品を買う", "s) アイテムを売る",
                "g) アイテムを取る", "d) アイテムを置く")):
            return ScreenMatch(ScreenKind.STORE, "complete-store-menu", menu_y, offset_x)
    # core/player-processor.cpp:302-313; window/main-window-util.h:7-8;
    # main-window-row-column.h:72-73; main-window-left-frame.cpp:168-181.
    # Map cells begin after COL_MAP=12 and depth is at (width-8,height-1).
    # Real Windows command waits hide the cursor; all captured modal/prompt
    # screens show it. Visibility corroborates '@', layout, and fresh state.
    cursor = screen.get("cursor")
    if isinstance(width, int) and isinstance(height, int) and width >= 80 and height >= 24 \
            and len(lines) == height and isinstance(cursor, Mapping) \
            and cursor.get("visible") is False:
        y, x = cursor.get("y"), cursor.get("x")
        status = any(lines[row][:12].strip() for row in range(1, min(15, height - 1)))
        depth = lines[height - 1]
        depth_anchor = bool(depth.strip()) and _cell_width(depth) >= width - 8
        corroborated = _state_player_matches_cursor(state, x, y) \
            if isinstance(x, int) and isinstance(y, int) else None
        if isinstance(y, int) and isinstance(x, int) and 1 <= y < height - 1 and 12 < x < width - 1 \
                and status and depth_anchor and _char_at_cell(lines[y], x) == "@" and corroborated is not False:
            return ScreenMatch(ScreenKind.COMMAND, "layout-player-cursor", y, x)
    return ScreenMatch(ScreenKind.UNKNOWN, "unrecognized")


@dataclass(frozen=True)
class Continuation:
    kinds: frozenset[ScreenKind]
    keys: str
    feature: str | tuple[str, ...] | None = None
    exact_feature: bool = False
    optional: bool = False
    feature_pattern: bool = False


@dataclass
class Operation:
    sequence: int | None
    owner: str
    keys: str
    observation: object
    continuations: list[Continuation] = field(default_factory=list)
    response_grace: float = 0.0
    transport: Transport = Transport.TCP
    accepted_segments: list[str] = field(default_factory=list)
    business_outcome: str | None = None
    operation_reference: "OperationReference | None" = None
    accepted_segment_records: list["AcceptedSegment"] = field(default_factory=list)
    dropped_continuations: list[str] = field(default_factory=list)
    timing: dict[str, object] = field(default_factory=dict)
    work_record: dict | None = None
    magic_eater_wand_charges: int | None = None
    # Viewer-only copy of the Magic-Eater list this operation displayed.
    magic_eater_power_list: dict | None = None
    # The game answered the ``m`` command with command input (me_menu).
    magic_eater_command_refused: bool = False
    # The 95F cap lifted for the finale's expedition (angband_finale ``lifted``) when the operation
    # was submitted: recall_player's reset-recall-depth question is refused then
    # (angband_cap.reset_recall_depth).
    cap_lifted: bool = False
    # Angband's cap read with the policy when the operation was submitted (angband_cap ``cap``: the
    # speed ceiling included, supervisor 2026-11-27): the reset-recall-depth question is answered y
    # on that floor too (angband_cap.reset_recall_depth ``deepest``).  None: the 95F cap alone.
    angband_cap: int | None = None
    # The held climb switch's (dungeon, band shallowest, band deepest) when the operation was
    # submitted (dive_floor ``RECALL_RESET``, owner 2026-11-22 「城は45Fまでにする」): the
    # reset-recall-depth question is answered y on a band floor or a climb floor below it
    # (dive_floor.reset_recall_depth).
    climb_reset: tuple | None = None


@dataclass(frozen=True)
class OperationReference:
    sequence: int | None
    owner: str
    executor_scope: str
    admission_boundary: int


@dataclass(frozen=True)
class AcceptedSegment:
    ordinal: int
    role: str
    keys: str


@dataclass(frozen=True)
class OperationReceipt:
    reference: OperationReference
    accepted_segments: tuple[AcceptedSegment, ...]
    dropped_continuations: tuple[str, ...]
    terminal_kind: str
    barrier_sequence: int
    refusal: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "sequence": self.reference.sequence,
            "owner": self.reference.owner,
            "executor_scope": self.reference.executor_scope,
            "admission_boundary": self.reference.admission_boundary,
            "accepted_segments": [
                {"ordinal": item.ordinal, "role": item.role, "keys": item.keys}
                for item in self.accepted_segments
            ],
            "dropped_continuations": list(self.dropped_continuations),
            "terminal_kind": self.terminal_kind,
            "barrier_sequence": self.barrier_sequence,
            "refusal": self.refusal,
            "auxiliary_responses": [],
        }


SETTLEMENT_RESULTS = frozenset({
    "not-applicable", "effect-observed", "explicit-refusal",
    "no-effect-at-barrier", "partial",
})


@dataclass(frozen=True)
class PreparedIntent:
    subscriber: str
    sequence: int | None
    owner: str
    expected_keys: str
    before: object


@dataclass(frozen=True)
class AcceptedWatch:
    intent: PreparedIntent
    reference: OperationReference
    segment: AcceptedSegment


@dataclass(frozen=True)
class SettlementRecord:
    subscriber: str
    result: str
    watch: AcceptedWatch | None
    receipt: Mapping[str, object] | None


class OperationBarrierRegistry:
    """Shared prepared -> accepted -> settled operation-watch lifecycle."""

    def __init__(self) -> None:
        self._prepared: dict[str, PreparedIntent] = {}
        self._accepted: dict[str, AcceptedWatch] = {}

    def prepare(self, intent: PreparedIntent) -> None:
        self._prepared[intent.subscriber] = intent

    def cancel(self, subscriber: str) -> None:
        self._prepared.pop(subscriber, None)

    def accept(self, subscriber: str, operation: Operation,
               segment: AcceptedSegment) -> AcceptedWatch | None:
        intent = self._prepared.get(subscriber)
        reference = operation.operation_reference
        if intent is None or reference is None:
            return None
        if (intent.sequence, intent.owner) != (reference.sequence, reference.owner):
            return None
        watch = AcceptedWatch(intent, reference, segment)
        self._accepted[subscriber] = watch
        self._prepared.pop(subscriber, None)
        return watch

    def settle(self, subscriber: str, receipt: Mapping[str, object] | None,
               evaluator: Callable[[AcceptedWatch, Mapping[str, object]], str]
               ) -> SettlementRecord:
        watch = self._accepted.get(subscriber)
        if watch is None or not isinstance(receipt, Mapping):
            return SettlementRecord(subscriber, "not-applicable", watch, receipt)
        identity = (
            receipt.get("sequence"), receipt.get("owner"),
            receipt.get("executor_scope"), receipt.get("admission_boundary"),
        )
        expected = (
            watch.reference.sequence, watch.reference.owner,
            watch.reference.executor_scope, watch.reference.admission_boundary,
        )
        segments = receipt.get("accepted_segments")
        if identity != expected or not isinstance(segments, list) or not any(
            item.get("ordinal") == watch.segment.ordinal
            and item.get("keys") == watch.segment.keys
            for item in segments if isinstance(item, Mapping)
        ):
            return SettlementRecord(subscriber, "not-applicable", watch, receipt)
        result = evaluator(watch, receipt)
        if result not in SETTLEMENT_RESULTS or result == "not-applicable":
            raise ValueError(f"invalid matching settlement result: {result}")
        self._accepted.pop(subscriber, None)
        return SettlementRecord(subscriber, result, watch, receipt)


@dataclass(frozen=True)
class OperationResult:
    outcome: str
    operation: Operation
    board: Mapping[str, object] | None = None
    screen: ScreenMatch | None = None
    transport: KeyPostOutcome | None = None
    reason: str | None = None
    timing: dict[str, object] = field(default_factory=dict)
    # The stderr stop line: ``reason`` plus the game's input context (S0).
    stop_line: str | None = None


# Exact command-ending messages emitted by the device/read implementations.
# Keep this table deliberately closed: an unrelated message must never turn an
# absent owned prompt into success.  Anchors are in the sibling Hengband tree.
_ABSENT_PROMPT_MESSAGES = {
    "u": {
        "杖をうまく使えなかった。", "You failed to use the staff properly.",  # use-execution.cpp:79
        "この杖にはもう魔力が残っていない。", "The staff has no charges left.",  # :89
        "まずは杖を拾わなければ。", "You must first pick up the staffs.",  # :50
        "朦朧としていて杖を振れなかった！", "You are too stunned to use it!",  # :159
    },
    "a": {
        "魔法棒をうまく使えなかった。", "You failed to use the wand properly.",  # zapwand-execution.cpp:83
        "この魔法棒にはもう魔力が残っていない。", "The wand has no charges left.",  # :94
        "まずは魔法棒を拾わなければ。", "You must first pick up the wands.",  # :42
        "朦朧としていて魔法棒を振れなかった！", "You are too stunned to zap it!",  # :150
    },
    "z": {
        "うまくロッドを使えなかった。", "You failed to use the rod properly.",  # zaprod-execution.cpp:101
        "このロッドはまだ魔力を充填している最中だ。", "The rod is still charging.",  # :112
        "そのロッドはまだ充填中です。", "The rods are all still charging.",  # :119
        "まずはロッドを拾わなければ。", "You must first pick up the rods.",  # :49
        "朦朧としていてロッドを振れなかった！", "You are too stunned to zap it!",  # :163
    },
    "r": {
        "目が見えない。", "You can't see anything.",  # action-limited.cpp:91
        "明かりがないので見えない。", "You have no light.",  # :96
        "混乱していてできない！", "You are too confused!",  # :50
        "巻物なんて読めない。", "You cannot read.",  # read-execution.cpp:96
        "朦朧としていて読めなかった！", "You too stunned to read it!",  # :100
        "読める巻物がない。", "You have no scrolls to read.",  # cmd-read.cpp:42
    },
}
_TIMEWALK_MESSAGES = {
    "止まった時の中ではうまく働かないようだ。", "It shows no reaction.",
}  # action-limited.cpp:110; reached by all four execution paths.

CARRIED_IDENTIFY_OWNERS = frozenset({
    "identify:normal", "identify:dungeon-equipment", "identify:pack-pressure",
})

# store/purchase-order.cpp:204-260.  Each message returns directly to the store
# command loop and therefore positively terminates an owned purchase prompt.
_PURCHASE_REFUSAL_MESSAGES = {
    "\u305d\u3093\u306a\u306b\u30a2\u30a4\u30c6\u30e0\u3092\u6301\u3066\u306a\u3044\u3002",
    "You cannot carry that many different items.",
    "\u30b6\u30c3\u30af\u306b\u305d\u306e\u30a2\u30a4\u30c6\u30e0\u3092\u5165\u308c\u308b\u9699\u9593\u304c\u306a\u3044\u3002",
    "You cannot carry that many items.",
    "\u304a\u91d1\u304c\u8db3\u308a\u307e\u305b\u3093\u3002",
    "You do not have enough gold.",
    # purchase-order.cpp:170-178: an empty shelf answers 'p' at once,
    # before any item chooser (SOL-DESIGN-store-reentry-20261003 3.1).
    "\u73fe\u5728\u5546\u54c1\u306e\u5728\u5eab\u3092\u5207\u3089\u3057\u3066\u3044\u307e\u3059\u3002",
    "I am currently out of stock.",
}

# Owners of an in-store shop operation (policy_constants IN_STORE_*_REASON,
# SOL-DESIGN-store-reentry-20261003 3.1).  Spelled here so the executor needs
# no policy import.
_IN_STORE_BUY_OWNER = "shop:in-store-buy"
_IN_STORE_OPERATION_OWNERS = frozenset({
    _IN_STORE_BUY_OWNER, "shop:in-store-sell", "shop:in-store-inscribe",
    "town:overweight-surplus-sold:home-full",
})
# purchase-order.cpp prompt_to_buy through input_check_strict(DEFAULT_Y):
# any total.  An in-store buy gates on its exact total; this generic form
# recognizes the same prompt showing another total (a price mismatch).
_ANY_BUY_PRICE_PROMPTS = (
    r"\s*\u8cb7\u5024 \$\d+ \u3067\u8cb7\u3044\u307e\u3059\u304b\uff1f\[Y/n\]",
    r"\s*Do you buy for \$\d+\? \[Y/n\]",
)

# cmd-item/cmd-equipment.cpp:229-234,383-386 and
# store/store-key-processor.cpp:269-277.  These messages return to the outer
# store command wait without applying the requested equipment mutation.
_HOME_EQUIPMENT_REFUSAL_MESSAGES = {
    "ふーむ、どうやら呪われているようだ。",
    "Hmmm, it seems to be cursed.",
    "そのコマンドは店の中では使えません。",
    "That command does not work in stores.",
}


def _unchanged_equipment_operation(operation: Operation,
                                   board: Mapping[str, object]) -> bool:
    before = operation.observation
    if not isinstance(before, Mapping):
        return False
    return (
        before.get("inventory") == board.get("inventory")
        and before.get("equipment") == board.get("equipment")
    )

def _operation_messages(screen: Mapping[str, object], board: Mapping[str, object]) -> list[str]:
    """Return only evidence obtained at this operation's successful barrier."""
    rows = screen.get("lines", ())
    messages = [str(rows[0]).rstrip()] if isinstance(rows, Sequence) and rows else []
    delta = board.get("messages", ())
    if isinstance(delta, Sequence) and not isinstance(delta, (str, bytes)):
        messages.extend(str(message).rstrip() for message in delta)
    return [message for message in messages if message]


def _expected_prompt_absence_is_complete(
        operation: Operation, screen: Mapping[str, object], board: Mapping[str, object],
        before_state: Mapping[str, object] | None = None,
        after_state: Mapping[str, object] | None = None) -> bool:
    """Classify only source-proven terminal outcomes for an unused tail."""
    command = operation.accepted_segments[0][:1] if operation.accepted_segments else operation.keys[:1]
    if command not in _ABSENT_PROMPT_MESSAGES:
        return False
    endings = _ABSENT_PROMPT_MESSAGES.get(command, set()) | _TIMEWALK_MESSAGES
    # display-messages.cpp joins messages on row zero and renders history
    # repetitions as " <xN>". JSONL can omit a repeated message altogether:
    # message_sequence() counts distinct entries, not repeat_count increments.
    # Only the source chooser's TCP history can prove that latter transition;
    # an unchanged historical failure must never settle a new operation.
    def repeat_count(message: object, ending: str) -> int:
        match = re.fullmatch(re.escape(ending) + r"(?: <x([2-9]|[1-9][0-9]{1,3})>)?", str(message))
        return int(match[1] or 1) if match else 0

    messages = _operation_messages(screen, board)
    before_history = (before_state or {}).get("messages", ())
    after_history = (after_state or {}).get("messages", ())
    if any(
        any(message.startswith(ending) for message in messages)
        or (before_history and repeat_count(before_history[-1], ending)
            and next((count for message in reversed(after_history)
                      if (count := repeat_count(message, ending))), 0)
            > repeat_count(before_history[-1], ending))
        for ending in endings
    ):
        operation.business_outcome = "refused:source-command"
        return True

    # Passive item sensing calls disturb() before printing its feeling
    # (perception/simple-perception.cpp:91-112).  That can cancel an identify
    # chooser after the device command has run.  Treat only a fresh feeling
    # transition on this operation's still-unknown target as completion; the
    # staged target answer remains unposted.
    if operation.owner.startswith("identify:"):
        before = operation.observation if isinstance(operation.observation, Mapping) else {}
        before_items = {
            str(item.get("slot")): item for item in before.get("inventory", ())
            if isinstance(item, Mapping)
        }
        after_items = {
            str(item.get("slot")): item for item in board.get("inventory", ())
            if isinstance(item, Mapping)
        }
        pending = operation.continuations[0] if operation.continuations else None
        if pending is not None and ScreenKind.ITEM_TARGET in pending.kinds:
            slot = pending.keys[:1]
            old_target = before_items.get(slot)
            target = after_items.get(slot)
            same_item = old_target is not None and target is not None and all(
                old_target.get(key) == target.get(key)
                for key in ("tval", "sval", "name")
            )
            if (
                same_item
                and not bool(old_target.get("known"))
                and not bool(target.get("known"))
                and not old_target.get("pseudo_feeling")
                and bool(target.get("pseudo_feeling"))
            ):
                return True

        # Waking a monster can interrupt an identify staff's target chooser.
        # The wake-up text has two source-defined forms; require the exact
        # suffix plus an unchanged charged source and unchanged unknown target.
        pending_target = operation.continuations[0] if operation.continuations else None
        accepted_source = operation.accepted_segments[-1][:1] if len(operation.accepted_segments) > 1 else ""
        if pending_target is not None and ScreenKind.ITEM_TARGET in pending_target.kinds \
                and accepted_source and any(
                    message.endswith(("\u304c\u76ee\u3092\u899a\u307e\u3057\u305f\u3002", " wakes up."))
                    for message in _operation_messages(screen, board)
                ):
            old_source = before_items.get(accepted_source)
            source = after_items.get(accepted_source)
            source_unchanged = (
                old_source is not None and source is not None
                and old_source.get("tval") == TVAL_STAFF
                and old_source.get("charges") is not None
                and old_source.get("charges") == source.get("charges")
                and all(old_source.get(key) == source.get(key)
                        for key in ("tval", "sval", "name", "count"))
            )
            target_slot = pending_target.keys[:1]
            old_target = before_items.get(target_slot)
            target = after_items.get(target_slot)
            target_unchanged = (
                old_target is not None and target is not None
                and all(old_target.get(key) == target.get(key) for key in (
                    "tval", "sval", "name", "count", "charges", "known",
                    "fully_known", "pseudo_feeling",
                ))
                and not bool(target.get("known"))
                and not bool(target.get("fully_known"))
            )
            if source_unchanged and target_unchanged:
                return True

    # Full-identify may legitimately omit the target prompt when the bound
    # target is already known, or after its selected one-shot source vanishes.
    # Compare the operation's originating board with this barrier state; a
    # mere command boundary or unchanged board is not positive evidence.
    if not operation.owner.startswith("identify:full"):
        return False
    before = operation.observation if isinstance(operation.observation, Mapping) else {}
    before_items = {
        str(item.get("slot")): item for item in before.get("inventory", ())
        if isinstance(item, Mapping)
    }
    after_items = {
        str(item.get("slot")): item for item in board.get("inventory", ())
        if isinstance(item, Mapping)
    }
    pending = operation.continuations[0] if operation.continuations else None
    if pending is not None and ScreenKind.ITEM_TARGET in pending.kinds:
        old_target = before_items.get(pending.keys[:1])
        target = after_items.get(pending.keys[:1])
        if old_target is not None and not bool(old_target.get("fully_known")) \
                and target is not None and bool(target.get("fully_known")):
            return True
    accepted_source = operation.accepted_segments[-1][:1] if len(operation.accepted_segments) > 1 else ""
    if accepted_source and accepted_source in before_items:
        old = before_items[accepted_source]
        identity = tuple(old.get(key) for key in ("tval", "sval", "name"))
        old_count = sum(
            int(item.get("count", 0)) for item in before_items.values()
            if tuple(item.get(key) for key in ("tval", "sval", "name")) == identity
        )
        new_count = sum(
            int(item.get("count", 0)) for item in after_items.values()
            if tuple(item.get(key) for key in ("tval", "sval", "name")) == identity
        )
        if new_count < old_count:
            return True
    return False


def _same_barrier_value(
        state: Mapping[str, object], record: Mapping[str, object], key: str) -> bool:
    """Compare emitter values that bind a store record to the TCP state stop."""
    return key in state and key in record and state[key] == record[key]


# view/display-store.cpp display_entry()/display_store_inventory()/
# display_store(), in the store's logical 80-column window centred like the
# command menu (see classify_screen): slot k's label "%c) " is at row k + 6,
# column 0; the item text starts at column 3 (symbol first when
# show_item_graph); the page indicator "(%dページ)"/"(Page %d)" is at row 5,
# column 20/22 and only while the stock spans several pages.  The name is cut
# where the next field is written: the weight at column 67 in the Home and
# Museum, at column 60 in the other stores (the Japanese columns, which the
# English ones do not precede).
_STORE_ITEM_ROW = 6
_STORE_ITEM_TEXT_COLUMN = 3
_STORE_PAGE_ROW = 5
_STORE_PAGE_COLUMN = 20
_STORE_NAME_END_COLUMN = {7: 67, 9: 67}  # StoreSaleType HOME, MUSEUM
_STORE_NAME_END_COLUMN_DEFAULT = 60


def _store_slot_label(position: int) -> str:
    return chr(ord("a") + position) if position < 26 else chr(ord("A") + position - 26)


def _cells(row: str, start: int, end: int) -> str:
    """Return the glyphs that lie wholly within cells [start, end)."""
    cell, out = 0, []
    for char in row:
        width = _cell_width(char)
        if cell >= start and cell + width <= end:
            out.append(char)
        cell += width
        if cell >= end:
            break
    return "".join(out)


def _store_name_on_row(text: str, name: str, field_width: int) -> bool:
    """The whole name ends the item text, or the text was cut at its field."""
    shown = text.rstrip()
    if not name:
        return False
    if shown.endswith(name):
        return True
    if _cell_width(shown) < field_width - 1:  # a wide glyph may not fit the last cell
        return False
    return any(shown.endswith(name[:length]) for length in range(len(name) - 1, 0, -1))


def _store_page_is_on_screen(screen: Mapping[str, object], store: Mapping[str, object]) -> bool:
    """Every slot of the store row is drawn on its own row, on the shown page."""
    lines = screen.get("lines")
    width = screen.get("width")
    if not isinstance(lines, Sequence) or not isinstance(width, int) or width < 80:
        return False
    page_top, page_size = store.get("page_top"), store.get("page_size")
    stock_num, items = store.get("stock_num"), store.get("items")
    if not all(isinstance(value, int) for value in (page_top, page_size, stock_num)):
        return False
    if not isinstance(items, Sequence) or page_size <= 0 or page_top < 0 \
            or page_top % page_size != 0:
        return False
    if len(items) != max(0, min(page_size, stock_num - page_top)):
        return False
    origin = (width - 80) // 2
    name_end = _STORE_NAME_END_COLUMN.get(
        store.get("store_type"), _STORE_NAME_END_COLUMN_DEFAULT)

    def row(y: int) -> str:
        return str(lines[y]) if 0 <= y < len(lines) else ""

    label = re.compile(r"[a-zA-Z]\) ")
    for position, item in enumerate(items):
        letter = _store_slot_label(position)
        line = row(_STORE_ITEM_ROW + position)
        if not isinstance(item, Mapping) or item.get("letter") != letter \
                or _cells(line, origin, origin + _STORE_ITEM_TEXT_COLUMN) != f"{letter}) ":
            return False
        text = _cells(line, origin + _STORE_ITEM_TEXT_COLUMN, origin + name_end)
        if not _store_name_on_row(
                text, str(item.get("name", "")), name_end - _STORE_ITEM_TEXT_COLUMN):
            return False
    after = _cells(row(_STORE_ITEM_ROW + len(items)), origin,
                   origin + _STORE_ITEM_TEXT_COLUMN)
    if label.fullmatch(after):
        return False
    indicator = _cells(row(_STORE_PAGE_ROW), origin + _STORE_PAGE_COLUMN, origin + 80).strip()
    if stock_num > page_size:
        number = page_top // page_size + 1
        return indicator.startswith((f"({number}ページ)", f"(Page {number})"))
    return "ページ)" not in indicator and "(Page " not in indicator


def compose_barrier_board(
        state: Mapping[str, object], screen: Mapping[str, object], kind: ScreenKind,
        records: Iterable[Mapping[str, object]],
        timing: dict[str, object] | None = None,
        *, attach_store_record: Mapping[str, object] | None = None,
) -> tuple[dict[str, object] | None, list[Mapping[str, object]]]:
    """Build the sole policy board and preserve the physical observation order.

    TCP ``state`` is the base.  JSONL contributes only unread message diffs and,
    at a store command stop, the last fully bound current-page store payload.
    State HISTORY is deliberately not copied into the policy message delta.

    ``attach_store_record`` is the newest JSONL board written before the
    reader attached.  The TCP state carries no store payload and the game
    writes a store record only when the store screen is drawn or a key is
    processed, so a process started on an already-open store screen has no
    unread store record.  That older record may supply only the store payload
    (never messages) and only when no unread record carries one; it must pass
    the same state and screen binding as an unread record.
    """
    compose_started = time.perf_counter()
    ordered = [record for record in records if isinstance(record, Mapping)]
    deepcopy_started = time.perf_counter()
    board = copy.deepcopy(dict(state))
    deepcopy_ms = (time.perf_counter() - deepcopy_started) * 1000
    messages: list[str] = []
    for record in ordered:
        raw = record.get("messages", ())
        if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
            messages.extend(str(message) for message in raw)
    board["messages"] = messages
    if kind is not ScreenKind.STORE:
        board.pop("store", None)
        if timing is not None:
            timing["state_deepcopy_ms"] += deepcopy_ms
            timing["board_compose_ms"] += max(
                0.0, (time.perf_counter() - compose_started) * 1000 - deepcopy_ms)
        return board, ordered

    candidates = [
        record for record in ordered
        if isinstance(record.get("store"), Mapping)
    ]
    if not candidates and isinstance(attach_store_record, Mapping) and isinstance(
            attach_store_record.get("store"), Mapping):
        candidates = [attach_store_record]
    if not candidates:
        return None, ordered
    candidate = candidates[-1]
    from_attach = candidate is attach_store_record
    # These whole structures include floor/town/location, inventory/equipment,
    # gold, turn, and any page identity exported by either endpoint.
    required = ("floor", "player", "inventory", "equipment", "turn")
    if not all(_same_barrier_value(state, candidate, key) for key in required):
        return None, ordered
    store = candidate["store"]
    state_store = state.get("store")
    if isinstance(state_store, Mapping):
        for key in ("store_type", "page", "page_index", "page_top", "visible_start"):
            if key in state_store and state_store.get(key) != store.get(key):
                return None, ordered
    visible = "\n".join(str(line) for line in screen.get("lines", ()))
    items = store.get("items", ())
    if isinstance(items, Sequence) and items:
        names = [str(item.get("name", "")) for item in items if isinstance(item, Mapping)]
        # A long name is cut where the weight is written, so a page of only
        # such names (n1-b life-316: one artifact alone on the Home's page 2)
        # shows none of them whole; it must then bind slot by slot.
        if names and not any(name and name in visible for name in names) \
                and not _store_page_is_on_screen(screen, store):
            return None, ordered
    # A row written before the reader attached answers no posted key, so a
    # same-turn page change cannot be excluded by the state binding: the
    # screen must show exactly that row's page, slot by slot.
    if from_attach and not _store_page_is_on_screen(screen, store):
        return None, ordered
    deepcopy_started = time.perf_counter()
    board["store"] = copy.deepcopy(store)
    deepcopy_ms += (time.perf_counter() - deepcopy_started) * 1000
    if timing is not None:
        timing["state_deepcopy_ms"] += deepcopy_ms
        timing["board_compose_ms"] += max(
            0.0, (time.perf_counter() - compose_started) * 1000 - deepcopy_ms)
    return board, ordered


class OperationExecutor:
    """Own input until ACK/post fence, fresh screen, and fresh state complete."""

    def __init__(self, client=None, *, drain: Callable[[], object] | None = None,
                 wm_post: Callable[[str], bool] | None = None,
                 accepted: Callable[[Operation, str], None] | None = None,
                 work_receipt: Callable[[dict], None] | None = None,
                 input_context_shadow=None) -> None:
        from hengbot.input_context import (
            INPUT_CONTEXT_SHADOW_NAME, InputContextShadow, read_input_context,
        )
        from hengbot.runtime_paths import runtime_path

        self.client, self.drain, self.wm_post = client, drain or (lambda: None), wm_post
        # Slice S0 (plans/DESIGN-control-context-1022.md): the game's published
        # input context is recorded beside every classification and on every
        # stop line (jsonlog/input-context-shadow.jsonl); no decision reads it.
        self.input_context_shadow = input_context_shadow or InputContextShadow(
            runtime_path(INPUT_CONTEXT_SHADOW_NAME))
        self.last_input_context = read_input_context(None)
        self.accepted = accepted or (lambda _operation, _segment: None)
        self.work_receipt = work_receipt or (lambda _receipt: None)
        self.work_receipts = deque(maxlen=256)
        self.active: Operation | None = None
        self.ready_board: Mapping[str, object] | None = None
        self.ready_screen: ScreenMatch | None = None
        self.ready_screen_value: Mapping[str, object] | None = None
        self._bound_screen_value: Mapping[str, object] | None = None
        self._bound_state_value: Mapping[str, object] | None = None
        self.barrier_sequence = 0
        self.executor_scope = uuid.uuid4().hex
        self.state = ExecutorState.AWAITING_SCREEN

    @staticmethod
    def _new_timing() -> dict[str, object]:
        return {
            "ack_wait_ms": 0.0, "screen_wait_ms": 0.0,
            "screen_classification_ms": 0.0, "state_wait_ms": 0.0,
            "jsonl_drain_ms": 0.0, "jsonl_drain_bytes": 0,
            "jsonl_drain_records": 0, "jsonl_decode_ms": 0.0,
            "state_deepcopy_ms": 0.0, "board_compose_ms": 0.0,
            "posting_contract_settlement_ms": 0.0, "segments": 0,
            "requests": 0, "observation_epoch_refreshes": 0,
            "retry_send_added": False, "post_ack_grace_extended": False,
            "known_cells": 0, "request_first_byte_ms": 0.0,
            "first_last_byte_ms": 0.0, "request_json_decode_ms": 0.0,
            "response_bytes": 0, "control_requests": [],
        }

    def _classify(self, screen, state=None):
        from hengbot.input_context import current_input_state

        started = time.perf_counter()
        observed = current_input_state(screen, state)
        result = observed.match
        self.input_context_shadow.observe(
            self.active.owner if self.active is not None else None,
            observed, screen, screen_only=state is None)
        if self.active is not None:
            self.active.timing["screen_classification_ms"] += \
                (time.perf_counter() - started) * 1000
        return result

    @staticmethod
    def _is_warning_confirm(feature: str) -> bool:
        # Policy owns the bilingual source spelling; import it only when this
        # exceptional prompt is actually present to avoid module coupling.
        from hengbot.policy import WARNING_PROMPT_MESSAGE_PREFIXES

        return feature.startswith(WARNING_PROMPT_MESSAGE_PREFIXES)

    @staticmethod
    def _is_recall_depth_confirm(feature: str) -> bool:
        from hengbot.policy import RECALL_DEPTH_PROMPT_MESSAGE_PREFIXES

        # spells-world.cpp recall_player is the only source of this question:
        # a Word of Recall activation underground, on a floor shallower than
        # the saved depth, with no recall active.  Whichever operation caused
        # that activation, the same answer (a refusal that keeps the deepest
        # floor, but y at the Angband cap, angband_cap.reset_recall_depth)
        # never changes the trip, so the question is answered for every owner.  An
        # owner list fell behind each new dungeon-side reader
        # (breeder-breakthrough:recall 2026-10-16, fixedquest:claim:return
        # 2026-10-26, esp-threat:leave-recall n1-c life-103 2026-11-02 06:49).
        return feature.startswith(RECALL_DEPTH_PROMPT_MESSAGE_PREFIXES)

    @staticmethod
    def _is_follow_teleport_confirm(feature: str) -> bool:
        from hengbot.policy import FOLLOW_TELEPORT_PROMPT_MESSAGE_PREFIXES

        # spells-teleport.cpp teleport_away_followable asks it during a
        # monster's turn, so it can follow any posted command (n1-b lives
        # 201/308/309/324, n1-a life-492: melee, ranged:fire(-target),
        # summoner:ranged-kill:named-caster).  Owner decision 2026-11-06:
        # answer n whoever's input raised it.
        return feature.startswith(FOLLOW_TELEPORT_PROMPT_MESSAGE_PREFIXES)

    @staticmethod
    def _is_point_selector(screen_value) -> bool:
        from hengbot.policy import POINT_SELECTOR_PROMPTS

        lines = screen_value.get("lines", ()) if isinstance(screen_value, Mapping) else ()
        return bool(lines) and str(lines[0]).strip().startswith(POINT_SELECTOR_PROMPTS)

    @staticmethod
    def _state_hallucinated(state) -> bool:
        player = state.get("player") if isinstance(state, Mapping) else None
        status = player.get("status") if isinstance(player, Mapping) else None
        return isinstance(status, Mapping) and bool(status.get("hallucinated", False))

    def _finish_board(self, state, screen_value, match, *, bootstrap: bool = False):
        started = time.perf_counter()
        records = self.drain()
        drained_at = time.perf_counter()
        if records is None:
            records = ()
        timing = self.active.timing if self.active is not None else None
        if timing is not None:
            timing["jsonl_drain_ms"] += (drained_at - started) * 1000
            timing["jsonl_drain_records"] += len(records)
            drain_timing = getattr(self.drain, "last_timing", {})
            timing["jsonl_drain_bytes"] += int(drain_timing.get("bytes", 0))
            timing["jsonl_decode_ms"] += float(drain_timing.get("decode_ms", 0.0))
        # Only the first boundary of a process may bind the store record the
        # game wrote before this reader attached (a start/resume on an open
        # store screen); every later barrier follows its own posted keys.
        attach_store_record = None
        if bootstrap:
            attach = getattr(self.drain, "store_record_at_attach", None)
            attach_store_record = attach() if callable(attach) else None
        board, _ordered = compose_barrier_board(
            state, screen_value, match.kind, records, timing,
            attach_store_record=attach_store_record)
        if board is None:
            return None
        if timing is not None:
            grid_map = board.get("grid_map", {})
            palette = grid_map.get("palette", ()) if isinstance(grid_map, Mapping) else ()
            timing["known_cells"] = sum(
                int(run[2]) for run in grid_map.get("runs", ())
                if isinstance(run, Sequence) and len(run) >= 4
                and isinstance(run[3], int) and run[3] < len(palette)
                and isinstance(palette[run[3]], Sequence) and len(palette[run[3]]) >= 4
                and bool(palette[run[3]][3])
            ) if isinstance(grid_map, Mapping) else 0
        return board

    def observe_boundary(self, *, deadline: float) -> OperationResult:
        if self.client is None:
            return self._terminal(None, "bootstrap", "wm-only degraded mode", transport_name="wm-only")
        return self._observe_decidable(None, deadline)

    def cancel_in_store_terminal(self, result: OperationResult, *, deadline: float) -> OperationResult:
        """Cancel a failed IST operation, retaining its ownership and receipts.

        No transaction segment is retried. Read a fresh screen, send only
        Escape, and require the usual state-bound barrier before continuing.
        A failed cancellation remains a transport incident.
        """
        operation = result.operation
        if (operation is None or operation.owner not in _IN_STORE_OPERATION_OWNERS
                or self.active is not None or self.client is None):
            return result
        screen = self._request("screen", deadline, term=0, attrs=False)
        if screen is None:
            return result
        match = self._classify(screen)
        if match.kind is ScreenKind.DEATH:
            return self._death(operation, match)
        operation.dropped_continuations.extend(step.keys for step in operation.continuations)
        operation.continuations.clear()
        operation.business_outcome = "failed:terminal"
        self.active = operation
        return self._post_and_barrier("\x1b", deadline, role="exit")

    def submit(self, operation: Operation, *, deadline: float) -> OperationResult:
        if self.active is not None:
            # Admission refusal must never retire or poison the owning operation.
            # This is the causal gate used by every producer, not merely a check
            # immediately in front of the transport.
            return OperationResult(
                "busy", operation, reason=f"input owned by {self.active.owner}"
            )
        if self.ready_board is None:
            return self._terminal(operation, "admission", "no fresh ready observation")
        if self.ready_screen is None or self.ready_screen.kind not in (
                ScreenKind.COMMAND, ScreenKind.STORE):
            return self._terminal(operation, "admission", "command or store screen required")
        # These commands belong exclusively to the map command language. Even
        # a coherent Home board cannot authorize them at a STORE input wait.
        if self.ready_screen.kind is ScreenKind.STORE:
            first = operation.keys[:1]
            # Policy-driven executors retain the policy: envelope in receipts.
            # Interpret the enclosed producer for admission, preserving the
            # original owner identity for confirmation and ownership telemetry.
            producer = operation.owner.removeprefix("policy:")
            # An in-store operation owner is a store producer whatever its
            # family prefix (the Home-full surplus sale posts its store sale
            # as ``town:overweight-surplus-sold:home-full``).
            store_producer = producer.startswith((
                "shop:", "home:", "equipment-transaction:",
            )) or producer in _IN_STORE_OPERATION_OWNERS
            if (first in "EqruazRfvkToDFl012346789\\<>+`"
                    or first in "swtgd{}5" and not store_producer):
                return self._terminal(operation, "admission", "map command on store screen")
        self.ready_board = None
        operation.operation_reference = OperationReference(
            operation.sequence, operation.owner, self.executor_scope,
            self.barrier_sequence,
        )
        self.active = operation
        operation.timing = self._new_timing()
        if hasattr(self.client, "start_request_timings"):
            self.client.start_request_timings()
        return self._post_and_barrier(operation.keys, deadline, role="transaction")

    def _request(self, op: str, deadline: float, **fields):
        self.state = ExecutorState.AWAITING_SCREEN if op == "screen" else ExecutorState.AWAITING_STATE
        started = time.perf_counter()
        result = self.client.request(
            op, deadline=deadline, retry_until_deadline=True, **fields
        )
        from hengbot.input_context import read_input_context

        self.last_input_context = read_input_context(result)
        if self.active is not None:
            self.active.timing[f"{op}_wait_ms"] += (time.perf_counter() - started) * 1000
        return result

    def _answer_observed_level_up(
            self, operation: Operation | None, match: ScreenMatch,
            deadline: float, *, answer_level_up: bool = True,
            answer_genocide: bool = True) -> OperationResult:
        """Answer a level-up modal found at an observation, once per kind.

        The stat choice is the row then ``y``.  The patron's symbol-genocide
        prompt (REW_GENOCIDE at the same level-up, n1-a life-547) may also be
        left open across a restart; it gets the no-target symbol
        (GENOCIDE_NO_TARGET_SYMBOL).  A second sighting of either stops as
        before.
        """
        if match.kind is ScreenKind.GENOCIDE_SYMBOL:
            keys, answer_genocide = GENOCIDE_NO_TARGET_SYMBOL, False
        else:
            keys, answer_level_up = match.feature + "y", False
        outcome = self.client.post_keys(
            keys, expected_count=len(keys), deadline=deadline)
        if outcome.status is not KeyPostStatus.ACCEPTED:
            return self._terminal(
                operation, "keys", outcome.reason or outcome.status.value,
                match, outcome)
        return self._observe_decidable(
            operation, deadline, answer_level_up=answer_level_up,
            answer_genocide=answer_genocide)

    def _observe_decidable(self, operation: Operation | None, deadline: float,
                           *, answer_level_up: bool = True,
                           answer_genocide: bool = True) -> OperationResult:
        screen_value = self._request("screen", deadline, term=0, attrs=False)
        if screen_value is None:
            return self._terminal(operation, "screen", "read-only request failed")
        match = self._classify(screen_value)
        if match.kind is ScreenKind.DEATH:
            return self._death(operation, match)
        if (match.kind is ScreenKind.LEVEL_UP_STAT and answer_level_up) or \
                (match.kind is ScreenKind.GENOCIDE_SYMBOL and answer_genocide):
            return self._answer_observed_level_up(
                operation, match, deadline, answer_level_up=answer_level_up,
                answer_genocide=answer_genocide)
        if match.kind not in (ScreenKind.COMMAND, ScreenKind.STORE):
            return self._terminal(operation, "classification", match.feature, match)
        screen_epoch = self.client.observation_epoch
        state = self._request("state", deadline, map=True)
        if state is None:
            return self._terminal(operation, "state", "read-only request failed", match)
        if self.client.observation_epoch != screen_epoch:
            # The state retry invalidated S. Restart S -> T within the original
            # caller deadline; the deadline selects failure, never readiness.
            return self._observe_decidable(
                operation, deadline, answer_level_up=answer_level_up,
                answer_genocide=answer_genocide)
        match = self._classify(screen_value, state)
        if (match.kind is ScreenKind.LEVEL_UP_STAT and answer_level_up) or \
                (match.kind is ScreenKind.GENOCIDE_SYMBOL and answer_genocide):
            return self._answer_observed_level_up(
                operation, match, deadline, answer_level_up=answer_level_up,
                answer_genocide=answer_genocide)
        if match.kind not in (ScreenKind.COMMAND, ScreenKind.STORE):
            return self._terminal(operation, "classification", match.feature, match)
        board = self._finish_board(
            state, screen_value, match,
            bootstrap=operation is None and self.barrier_sequence == 0)
        if board is None:
            return self._terminal(
                operation, "store-state",
                "missing or mismatching current store page", match)
        self.ready_board, self.ready_screen, self.ready_screen_value, self.state = (
            board, match, screen_value, ExecutorState.READY)
        self.barrier_sequence += 1
        self._bound_screen_value, self._bound_state_value = screen_value, state
        holder = operation or Operation(None, "bootstrap", "", state)
        return OperationResult("ready" if operation is None else "completed", holder, board, match)

    def _post_and_barrier(self, keys: str, deadline: float, *, role: str = "answer") -> OperationResult:
        assert self.active is not None
        # One logical validation seam for TCP, WM and every executor-released
        # prompt/tail segment. The verdict is shadow-only in slice 0.
        from hengbot.town_work import frame_site, manifest, town_context, validate_emit
        import sys
        caller = sys._getframe(1)
        site = frame_site(caller)
        work = self.active.work_record
        segment_work = (dict(work, key=keys, segment_producer=site,
                             segment_line=caller.f_lineno, segment_role=role)
                        if work and site in manifest() else None)
        board = self._bound_state_value or self.active.observation
        if town_context(self.active.observation) and not town_context(board):
            board = self.active.observation
        receipt = validate_emit(board, keys, segment_work,
                                seam='executor-post', producer=site)
        self.work_receipts.append(receipt)
        self.work_receipt(receipt)
        if self.active.transport is Transport.WM:
            return self._post_wm(keys, deadline, role=role)
        try:
            notation = raw_keys_to_macro_notation(keys)
        except ValueError as error:
            return self._terminal(self.active, "encoding", str(error))
        self.state = ExecutorState.AWAITING_KEYS_ACK
        ack_started = time.perf_counter()
        outcome = self.client.post_keys(notation, expected_count=len(keys), deadline=deadline)
        self.active.timing["ack_wait_ms"] += (time.perf_counter() - ack_started) * 1000
        if outcome.status is KeyPostStatus.REJECTED and outcome.reason == self.client.BACKPRESSURE_ERROR:
            # Atomic rejection inserted zero bytes. Re-observe the screen and the
            # state-bound item/operation premise before the sole retry, retaining
            # the operation's original deadline (spec section 4 backpressure row).
            screen_value = self._request("screen", deadline, term=0, attrs=False)
            match = self._classify(screen_value) if screen_value is not None else None
            state_value = self._request("state", deadline, map=True) if match is not None else None
            rebound = self._classify(screen_value, state_value) \
                if screen_value is not None and state_value is not None else None
            if screen_value != self._bound_screen_value \
                    or state_value != self._bound_state_value \
                    or rebound != match:
                return self._terminal(self.active, "backpressure", "prompt changed before retry", match, outcome)
            self.state = ExecutorState.AWAITING_KEYS_ACK
            self.active.timing["retry_send_added"] = True
            ack_started = time.perf_counter()
            outcome = self.client.post_keys(notation, expected_count=len(keys), deadline=deadline)
            self.active.timing["ack_wait_ms"] += (time.perf_counter() - ack_started) * 1000
        if outcome.status is not KeyPostStatus.ACCEPTED:
            return self._terminal(self.active, "keys", outcome.reason or outcome.status.value, transport=outcome)
        self.active.accepted_segments.append(keys)
        self.active.timing["segments"] += 1
        self.active.accepted_segment_records.append(AcceptedSegment(
            len(self.active.accepted_segment_records), role, keys,
        ))
        self.accepted(self.active, keys)
        observation_deadline = max(
            deadline, time.monotonic() + self.active.response_grace
        )
        self.active.timing["post_ack_grace_extended"] = bool(
            self.active.timing["post_ack_grace_extended"]
        ) or observation_deadline > deadline
        return self._after_post(observation_deadline, outcome)

    def _post_wm(self, keys: str, deadline: float, *, role: str) -> OperationResult:
        if self.client is None or self.wm_post is None:
            return self._terminal(self.active, "wm", "wm-only degraded mode", transport_name="wm-only")
        posted = ""
        for char in keys:
            if not self.wm_post(char):
                return self._terminal(self.active, "wm-post", f"partial PostMessage prefix={posted!r}", transport_name="wm")
            posted = posted + char
        self.active.accepted_segments.append(keys)
        self.active.accepted_segment_records.append(AcceptedSegment(
            len(self.active.accepted_segment_records), role, keys,
        ))
        self.accepted(self.active, keys)
        self.state = ExecutorState.AWAITING_WM_FENCE
        if self.client.request("info", deadline=deadline) is None:
            return self._terminal(self.active, "wm-fence", "info request failed", transport_name="wm")
        return self._after_post(deadline, None)

    def _after_post(self, deadline: float, outcome: KeyPostOutcome | None) -> OperationResult:
        screen_value = self._request("screen", deadline, term=0, attrs=False)
        if screen_value is None:
            return self._terminal(self.active, "screen", "read-only request failed", transport=outcome)
        match = self._classify(screen_value)
        if self._character_dump_transition_pending(match, screen_value):
            # The character command is asynchronous on the headless Linux
            # terminal.  In particular, the first screen read after posting
            # `f`, Enter, or the closing Escape can still show the character sheet.
            # Keep ownership while that posted key is pending, but only for a
            # short bounded interval; an unrelated character sheet never
            # reaches this path.
            wait_until = min(deadline, time.monotonic() + 2.0)
            while match.kind is ScreenKind.CHARACTER \
                    and wait_until - time.monotonic() > 0.05:
                time.sleep(min(0.025, wait_until - time.monotonic()))
                screen_value = self._request("screen", wait_until, term=0, attrs=False)
                if screen_value is None:
                    return self._terminal(
                        self.active, "screen", "read-only request failed", transport=outcome)
                match = self._classify(screen_value)
        self.state = ExecutorState.CONTINUATION
        if match.kind is ScreenKind.DEATH:
            return self._death(self.active, match)
        from hengbot.me_menu_uses import advance_menus
        menu_result = advance_menus(self, screen_value, match, deadline, outcome)
        if menu_result is not None:
            return menu_result
        if match.kind is ScreenKind.MORE:
            return self._post_and_barrier(" ", deadline, role="auxiliary-request")
        if match.kind is ScreenKind.LEVEL_UP_STAT:
            # Queued atomically, then consumed by the selection and input_check
            # reads in order.
            return self._post_and_barrier(match.feature + "y", deadline,
                                          role="auxiliary-request")
        if match.kind is ScreenKind.GENOCIDE_SYMBOL:
            # A patron's reward at the level-up this operation's kill granted
            # (n1-a life-547, owner=melee).  No operation schedules this
            # prompt; Escape repeats it, so the no-target symbol closes it.
            return self._post_and_barrier(GENOCIDE_NO_TARGET_SYMBOL, deadline,
                                          role="auxiliary-request")
        if match.kind is ScreenKind.SELF_KNOWLEDGE_PAGE:
            # Any quaff (an unknown flavour too) or cast can open
            # self_knowledge; nothing to answer but the pages, then the close.
            return self._post_and_barrier(" ", deadline, role="auxiliary-request")
        if match.kind is ScreenKind.SELF_KNOWLEDGE_FINAL:
            return self._post_and_barrier("\x1b", deadline, role="exit")
        if self.active.owner.startswith("identify:full"):
            if match.kind is ScreenKind.IDENTIFY_VIEWER_PAGE:
                # screen_object() owns an arbitrary number of attribute pages.
                return self._post_and_barrier(" ", deadline, role="auxiliary-request")
            if match.kind is ScreenKind.IDENTIFY_VIEWER_FINAL:
                return self._post_and_barrier("\x1b", deadline, role="exit")
        if (
            match.kind is ScreenKind.CONFIRM
            and self._is_follow_teleport_confirm(match.feature)
        ):
            # Answered ahead of the operation's own continuations: the
            # question interrupts the command from a monster's turn and is
            # never one of the prompts the operation scheduled answers for.
            return self._post_and_barrier("n", deadline, role="answer")
        if (
            not self.active.continuations
            and self._is_point_selector(screen_value)
        ):
            # n1-c life-146: native travel under hallucination left the point
            # selector open (tgt_pt_prepare offers only the player's grid, so
            # the landmark and '.' select nothing).  Owner decision
            # 2026-11-06: no place-specified movement while hallucinated, so
            # close the selector; the policy walks from the next board.
            prompt_state = self._request("state", deadline, map=True)
            if prompt_state is None:
                return self._terminal(
                    self.active, "state", "prompt binding failed", match, outcome)
            if self._state_hallucinated(prompt_state):
                self.active.business_outcome = "failed:point-hallucinated"
                return self._post_and_barrier("\x1b", deadline, role="exit")
        while self.active.continuations:
            continuation = self.active.continuations[0]
            expected_features = (
                continuation.feature
                if isinstance(continuation.feature, tuple)
                else (continuation.feature,)
            )
            feature_matches = continuation.feature is None or any(
                (continuation.feature_pattern and re.fullmatch(feature, match.feature) is not None)
                or match.feature == feature
                or (
                    not continuation.exact_feature
                    and match.feature.rstrip().endswith(feature.rstrip())
                )
                for feature in expected_features if feature is not None
            )
            equipped_identify = self.active.owner in {
                "identify:full-equipped", "identify:normal-equipped",
            }
            normal_carried = self.active.owner in CARRIED_IDENTIFY_OWNERS
            if self.active.owner in {
                    "identify:full", "identify:full-equipped", "identify:normal",
                    "identify:normal-equipped", "identify:device", "loot:identify-floor-item",
                    "quest:sweep:identify", "home-disposal:identify-before-sale",
            } and match.kind is ScreenKind.ITEM_TARGET \
                    and ScreenKind.ITEM_TARGET in continuation.kinds:
                # Historical chains use the normal tuple even for *Identify*.
                # Bind the target text to the operation, rather than accepting
                # both kinds or limiting full text to equipped items.
                target_prompts = (
                    ("*Identify* which item?", "どのアイテムを*鑑定*しますか?")
                    if self.active.owner in {"identify:full", "identify:full-equipped"}
                    else ("Identify which item?", "どのアイテムを鑑定しますか?")
                )
                feature_matches = match.feature.endswith(target_prompts) and (
                    self.active.owner in {"identify:full", "identify:full-equipped"}
                    or feature_matches
                )
            if match.kind in continuation.kinds and feature_matches:
                if equipped_identify or normal_carried:
                    prompt_state = self._request("state", deadline, map=True)
                    if prompt_state is None:
                        return self._terminal(
                            self.active, "state", "prompt binding failed", match, outcome)
                    self._bound_screen_value, self._bound_state_value = screen_value, prompt_state
                    if match.kind is ScreenKind.ITEM_SOURCE or normal_carried:
                        if normal_carried and match.kind is ScreenKind.ITEM_TARGET \
                                and not match.feature.startswith(("(Inven:", "(持ち物:")):
                            break
                        before = self.active.observation
                        old_items = before.get("inventory", ()) if isinstance(before, Mapping) else ()
                        old = next((item for item in old_items
                                    if isinstance(item, Mapping)
                                    and item.get("slot") == continuation.keys), None)
                        identity_fields = ("tval", "sval", "name")
                        sources = [item for item in prompt_state.get("inventory", ())
                                   if isinstance(item, Mapping) and old is not None
                                   and all(item.get(field) == old.get(field)
                                           for field in identity_fields)]
                        if normal_carried and match.kind is ScreenKind.ITEM_TARGET:
                            # Identical unidentified items can occupy separate
                            # slots. Prefer the intended, still-matching slot;
                            # only relocation requires a unique identity match.
                            addressed = [item for item in sources
                                         if item.get("slot") == continuation.keys]
                            if len(addressed) == 1:
                                sources = addressed
                        if len(sources) != 1:
                            break
                        if normal_carried and match.kind is ScreenKind.ITEM_SOURCE:
                            # Validate the device kind as well as its identity;
                            # the current slot must still be an identify source.
                            from hengbot.model import (
                                TVAL_STAFF, SV_STAFF_IDENTIFY, TVAL_ROD,
                                SV_ROD_IDENTIFY, TVAL_SCROLL, SV_SCROLL_IDENTIFY,
                            )
                            expected = {
                                "u": (TVAL_STAFF, SV_STAFF_IDENTIFY),
                                "z": (TVAL_ROD, SV_ROD_IDENTIFY),
                                "r": (TVAL_SCROLL, SV_SCROLL_IDENTIFY),
                            }.get(self.active.keys[:1])
                            if expected != (sources[0].get("tval"), sources[0].get("sval")):
                                break
                        answer = str(sources[0].get("slot", ""))
                        if not re.fullmatch(r"[a-z]", answer):
                            break
                        if not any(re.search(r"(?<![a-z])" + re.escape(answer) + r"\) ", str(row))
                                   for row in screen_value.get("lines", ())[1:]):
                            break
                    elif match.kind is ScreenKind.ITEM_TARGET:
                        if match.feature.startswith(("(Inven:", "(持ち物:")):
                            if "'/'" not in match.feature:
                                break
                            return self._post_and_barrier(
                                "/", deadline, role="auxiliary-request")
                        if not match.feature.startswith(("(Equip:", "(装備品:")):
                            break
                        from hengbot.policy_constants import EQUIPMENT_SLOT_KEY
                        slot = next((slot for slot, label in EQUIPMENT_SLOT_KEY.items()
                                     if label == continuation.keys), None)
                        target = next((item for item in prompt_state.get("equipment", ())
                                       if isinstance(item, Mapping) and item.get("slot") == slot), None)
                        before = self.active.observation
                        old_targets = before.get("equipment", ()) if isinstance(before, Mapping) else ()
                        old_target = next((item for item in old_targets
                                           if isinstance(item, Mapping) and item.get("slot") == slot), None)
                        if target is None or old_target is None or any(
                                target.get(field) != old_target.get(field)
                                for field in ("tval", "sval", "name")):
                            break
                        answer = EQUIPMENT_SLOT_KEY[slot]
                        if not any(re.search(r"(?<![a-z])" + re.escape(answer) + r"\) ", str(row))
                                   for row in screen_value.get("lines", ())[1:]):
                            break
                    else:
                        break
                    self.active.continuations.pop(0)
                    return self._post_and_barrier(answer, deadline, role="answer")
                if self.active.owner.startswith("town:enchant-launcher-") \
                        and match.feature.endswith((
                            "Enchant which item?", "どのアイテムを強化しますか?",
                        )):
                    if match.feature.startswith(("(Inven:", "(持ち物:")):
                        prompt_state = self._request("state", deadline, map=True)
                        if prompt_state is None:
                            return self._terminal(
                                self.active, "state", "prompt binding failed", match, outcome)
                        self._bound_screen_value, self._bound_state_value = screen_value, prompt_state
                        return self._post_and_barrier(
                            "/", deadline, role="auxiliary-request")
                    advertised = re.search(r"([a-z])-([a-z])", match.feature)
                    target = continuation.keys
                    if advertised is None or not re.fullmatch(r"[a-z]", target) \
                            or not advertised.group(1) <= target <= advertised.group(2):
                        break
                    if not match.feature.startswith(("(Equip:", "(装備品:")):
                        break
                if continuation.keys == "/" and match.kind in (
                        ScreenKind.ITEM_SOURCE, ScreenKind.ITEM_TARGET) \
                        and "'/'" not in match.feature:
                    break
                if match.kind is ScreenKind.DUNGEON_CHOICE and not recall_destination_listed(
                        screen_value.get("lines", ()), continuation.keys):
                    # Never answer a destination the chooser does not list.
                    break
                prompt_state = self._request("state", deadline, map=True)
                if prompt_state is None:
                    return self._terminal(self.active, "state", "prompt binding failed", match, outcome)
                self._bound_screen_value, self._bound_state_value = screen_value, prompt_state
                self.active.continuations.pop(0)
                return self._post_and_barrier(continuation.keys, deadline, role="answer")
            if continuation.optional:
                self.active.continuations.pop(0)
                continue
            break
        if match.kind is ScreenKind.BUILDING and not self.active.continuations:
            # A movement operation can land on a building entrance. The same
            # operation owns the resulting menu and must close it before its
            # command barrier is complete.
            return self._post_and_barrier("\x1b", deadline, role="exit")
        if (
            match.kind is ScreenKind.CONFIRM
            and self._is_warning_confirm(match.feature)
        ):
            return self._post_and_barrier("n", deadline, role="answer")
        if (
            match.kind is ScreenKind.CONFIRM
            and self._is_recall_depth_confirm(match.feature)
        ):
            # Owner 2026-11-19 「準備ができるまで鉄獄95Fで探索」: on the Angband cap's floor the
            # saved depth past it is set to this floor (angband_cap); owner 2026-11-22 「城は45F
            # までにする」: on a band floor of the climb switch's Castle too, and on a climb floor
            # below its band (owner 2026-11-22 「すぐ38〜42Fへ登る」, dive_floor); refused
            # everywhere else.
            from hengbot import angband_cap, dive_floor

            answer = "y" if (angband_cap.reset_recall_depth(
                self.active.observation, lifted=self.active.cap_lifted,
                deepest=self.active.angband_cap)
                or dive_floor.reset_recall_depth(
                    self.active.observation, self.active.climb_reset)) else "n"
            return self._post_and_barrier(answer, deadline, role="answer")
        if match.kind is ScreenKind.DUNGEON_CHOICE and self.active.keys[:1] in ("r", "z") \
                and self.active.business_outcome != RECALL_DESTINATION_UNCHOSEN:
            # D22: a surface recall read with no owned, listed destination.
            # Cancel the chooser (recall_player returns false and keeps the
            # scroll) and stop under a name at the following barrier.
            self.active.business_outcome = RECALL_DESTINATION_UNCHOSEN
            self.active.dropped_continuations.extend(
                item.keys for item in self.active.continuations)
            self.active.continuations.clear()
            return self._post_and_barrier("\x1b", deadline, role="exit")
        if (
            self.active.owner == _IN_STORE_BUY_OWNER
            and match.kind is ScreenKind.CONFIRM
            and self.active.continuations
            and ScreenKind.CONFIRM in self.active.continuations[0].kinds
            and any(re.fullmatch(prompt, match.feature) is not None
                    for prompt in _ANY_BUY_PRICE_PROMPTS)
        ):
            # SOL-DESIGN-store-reentry-20261003 3.1 (Q4): the purchase prompt
            # asks another total than the observed row's.  Decline it; the
            # policy ends the entry and trips the in-store breaker.
            self.active.business_outcome = "failed:price-mismatch"
            self.active.dropped_continuations.extend(
                item.keys for item in self.active.continuations
            )
            self.active.continuations.clear()
            return self._post_and_barrier("n", deadline, role="answer")
        if match.kind not in (ScreenKind.COMMAND, ScreenKind.STORE):
            if (self.active.owner in _IN_STORE_OPERATION_OWNERS
                    and self.active.business_outcome not in {
                        "failed:unowned-screen", "failed:terminal"}):
                # The IST operation owns its cancellation. Drop every item
                # answer, then require a fresh barrier after Escape; never
                # answer the unexpected chooser with a cached letter.
                self.active.business_outcome = "failed:unowned-screen"
                self.active.dropped_continuations.extend(
                    item.keys for item in self.active.continuations)
                self.active.continuations.clear()
                return self._post_and_barrier("\x1b", deadline, role="exit")
            return self._terminal(self.active, "continuation", f"unowned {match.kind.value}: {match.feature}", match, outcome)
        screen_epoch = self.client.observation_epoch
        state = self._request("state", deadline, map=True)
        if state is None:
            return self._terminal(self.active, "state", "read-only request failed", match, outcome)
        if self.client.observation_epoch != screen_epoch:
            self.active.timing["observation_epoch_refreshes"] += 1
            # Re-establish S -> T without reposting the accepted segment.
            screen_value = self._request("screen", deadline, term=0, attrs=False)
            if screen_value is None:
                return self._terminal(self.active, "screen", "read-only retry failed", transport=outcome)
            match = self._classify(screen_value)
            if match.kind not in (ScreenKind.COMMAND, ScreenKind.STORE):
                return self._terminal(self.active, "classification", match.feature, match, outcome)
            screen_epoch = self.client.observation_epoch
            state = self._request("state", deadline, map=True)
            if state is None or self.client.observation_epoch != screen_epoch:
                return self._terminal(self.active, "state", "incoherent read-only retry", match, outcome)
        match = self._classify(screen_value, state)
        if match.kind not in (ScreenKind.COMMAND, ScreenKind.STORE):
            return self._terminal(self.active, "classification", match.feature, match, outcome)
        if self.active.business_outcome == RECALL_DESTINATION_UNCHOSEN:
            return self._terminal(
                self.active, "recall-destination", "recall-destination-unchosen",
                match, outcome)
        board = self._finish_board(state, screen_value, match)
        if board is None:
            return self._terminal(
                self.active, "store-state",
                "missing or mismatching current store page", match, outcome)
        if (
            self.active.owner in _IN_STORE_OPERATION_OWNERS
            and match.kind is ScreenKind.STORE
            and any(
                message in STORE_FULL_SALE_MESSAGES
                for message in _operation_messages(screen_value, board)
            )
        ):
            # A full store refused the sale (store_check_num): the tail's 'y'
            # reached the command loop as a stray command, but the transport is
            # sound.  The store is full for this visit, not the in-store path
            # broken (n1-c life-217 2026-11-19 16:15:43 tripped the breaker on it).
            self.active.business_outcome = "refused:store-full"
        elif (
            self.active.owner in _IN_STORE_OPERATION_OWNERS
            and match.kind is ScreenKind.STORE
            and any(
                message in _HOME_EQUIPMENT_REFUSAL_MESSAGES
                for message in _operation_messages(screen_value, board)
            )
        ):
            # 「そのコマンドは店の中では使えません。」 after an in-store
            # operation: its keys reached the store command loop as commands
            # (SOL-DESIGN-store-reentry-20261003 3.1 breaker, Q5).
            self.active.business_outcome = "refused:store-command"
        if self.active.owner in {"shop:one-shot-buy", _IN_STORE_BUY_OWNER} and any(
                message in _PURCHASE_REFUSAL_MESSAGES
                for message in _operation_messages(screen_value, board)):
            self.active.business_outcome = "failed:purchase-refused"
            self.active.dropped_continuations.extend(
                item.keys for item in self.active.continuations
            )
            self.active.continuations.clear()
            if match.kind is ScreenKind.STORE:
                return self._post_and_barrier("\x1b", deadline, role="exit")
        if (
            self.active.owner.startswith("equipment-transaction:")
            and match.kind is ScreenKind.STORE
            and _unchanged_equipment_operation(self.active, board)
            and any(
                message in _HOME_EQUIPMENT_REFUSAL_MESSAGES
                for message in _operation_messages(screen_value, board)
            )
        ):
            self.active.business_outcome = "refused"
        # Spec section 4: at a successful command/store barrier an unused tail
        # is dropped only when fresh effects positively establish that the
        # source command ended.  Ambiguous absence remains a visible terminal.
        if self.active.continuations:
            self.input_context_shadow.residual(self.active.owner, screen_value)
            if not _expected_prompt_absence_is_complete(
                    self.active, screen_value, board, self._bound_state_value, state):
                return self._terminal(
                    self.active, "continuation", "expected prompt absent",
                    match, outcome)
            self.active.dropped_continuations.extend(
                item.keys for item in self.active.continuations
            )
            self.active.continuations.clear()
        if self.active.owner == "bounty:cashout" and any(
                isinstance(item, Mapping) and item.get("is_bounty")
                for item in board.get("inventory", ())):
            # A fresh command barrier still carrying wanted remains is a
            # refused/partial exchange, never permission to step off and retry.
            return self._terminal(
                self.active, "bounty-handover", "bounty-handover-refused",
                match, outcome)
        operation = self.active
        # Decision-only provenance: this board was obtained by the causal
        # screen/state barrier following this exact accepted operation.  JSONL
        # observations and bootstrap boards deliberately never carry it.
        board["_completed_operation_sequence"] = operation.sequence
        if operation.magic_eater_wand_charges is not None:
            board["_magic_eater_wand_charges"] = operation.magic_eater_wand_charges
        if operation.magic_eater_power_list is not None:
            board["_magic_eater_power_list"] = operation.magic_eater_power_list
        if operation.magic_eater_command_refused:
            board["_magic_eater_command_refused"] = True
        board["_completed_operation_owner"] = operation.owner
        assert operation.operation_reference is not None
        receipt = OperationReceipt(
            operation.operation_reference,
            tuple(operation.accepted_segment_records),
            tuple(operation.dropped_continuations),
            match.kind.value,
            self.barrier_sequence + 1,
            operation.business_outcome,
        )
        board["_completed_operation_receipt"] = receipt.as_dict()
        self.active = None
        self.ready_board, self.ready_screen, self.ready_screen_value, self.state = (
            board, match, screen_value, ExecutorState.READY)
        # The next operation is admitted on this observation, as after
        # _observe_decidable: its backpressure retry, absent-prompt history and
        # town-work receipts compare with it, not with an older barrier's
        # (n1-b life-348: the town state bound before a recall made every
        # dungeon post a town:blocked:work-contract:unmapped-producer receipt).
        self._bound_screen_value, self._bound_state_value = screen_value, state
        self.barrier_sequence += 1
        request_timings = self.client.take_request_timings() \
            if hasattr(self.client, "take_request_timings") else []
        grouped: list[dict[str, object]] = []
        for item in request_timings:
            if not grouped or grouped[-1]["request"] != item["request"]:
                grouped.append({
                    "request": item["request"], "kind": item["kind"],
                    "attempt_count": 0, "connect_count": 0,
                    "retry_count": 0, "response_bytes": 0, "attempts": [],
                })
            request = grouped[-1]
            request["attempt_count"] += 1
            request["connect_count"] += int(bool(item["connected"]))
            request["retry_count"] = max(
                int(request["retry_count"]), int(item["retry_count"])
            )
            request["response_bytes"] += int(item["response_bytes"])
            request["attempts"].append({
                key: item[key] for key in (
                    "request_first_byte_ms", "first_last_byte_ms",
                    "json_decode_ms", "response_bytes", "connected",
                )
            })
        operation.timing["requests"] = len(grouped)
        operation.timing["control_requests"] = grouped[:12]
        operation.timing["request_first_byte_ms"] = sum(
            float(item["request_first_byte_ms"]) for item in request_timings)
        operation.timing["first_last_byte_ms"] = sum(
            float(item["first_last_byte_ms"]) for item in request_timings)
        operation.timing["request_json_decode_ms"] = sum(
            float(item["json_decode_ms"]) for item in request_timings)
        operation.timing["response_bytes"] = sum(
            int(item["response_bytes"]) for item in request_timings)
        for key, value in tuple(operation.timing.items()):
            if key.endswith("_ms") and isinstance(value, float):
                operation.timing[key] = round(value, 3)
        return OperationResult(
            "completed", operation, board, match, outcome,
            timing=operation.timing,
        )

    def _character_dump_transition_pending(
            self, match: ScreenMatch, screen_value: Mapping[str, object]) -> bool:
        if match.kind is not ScreenKind.CHARACTER or self.active is None \
                or self.active.owner not in {
                    "periodic:character-dump", "town:character-dump",
                }:
            return False
        width, height = screen_value.get("width"), screen_value.get("height")
        if not isinstance(width, int) or not isinstance(height, int) \
                or width > 80 or height > 24:
            return False
        last_posted = self.active.accepted_segments[-1:] or []
        if not last_posted:
            return False
        last_keys = last_posted[0]
        if last_keys == "\x1b" and not self.active.continuations:
            return True
        next_required = next(
            (step for step in self.active.continuations if not step.optional), None)
        if last_keys == "\r" and next_required is not None \
                and ScreenKind.CHARACTER in next_required.kinds:
            return True
        return last_keys == "f" and bool(self.active.continuations) \
            and ScreenKind.CHARACTER not in self.active.continuations[0].kinds

    def _terminal(self, operation, phase, reason, screen=None, transport=None, transport_name=None):
        active = operation or self.active or Operation(None, "bootstrap", "", None)
        name = transport_name or active.transport.value
        self.active, self.ready_board, self.ready_screen, self.ready_screen_value, self.state = (
            None, None, None, None, ExecutorState.TERMINAL)
        request_id = transport.request_id if transport is not None else None
        status = transport.status.value if transport is not None else name
        from hengbot.input_context import stop_line_fields

        head = (f"<stuck-prompt> owner={active.owner} phase={phase} transport={status} "
                f"request_id={request_id}")
        detail = f"{head} reason={reason}"
        # The printed stop line also names the input the game waited for.
        # ``reason`` holds spaces, so the context fields precede it.
        stop_line = f"{head} {stop_line_fields(self.last_input_context)} reason={reason}"
        self.input_context_shadow.stop(stop_line)
        return OperationResult("stuck-prompt", active, None, screen, transport, detail,
                               stop_line=stop_line)

    def _death(self, operation, screen):
        active = operation or self.active or Operation(None, "bootstrap", "", None)
        self.active, self.ready_board, self.ready_screen, self.ready_screen_value, self.state = (
            None, None, None, None, ExecutorState.TERMINAL)
        self.input_context_shadow.stop(f"<player-death> feature={screen.feature}")
        return OperationResult(
            "player-death", active, None, screen,
            reason=f"<player-death> feature={screen.feature}",
        )
