"""Executor answers of a caster's cast, study and browse (realm_spells, realm_spell_book).

cmd-action/cmd-spell.cpp, each question answered at its own observed prompt (the walk of
me_menu.MagicEaterMenu, whose ``advance`` this reuses):

* cast ``m`` + book answer (realm_spells.book_letter) + spell letter (+ direction): do_cmd_cast (:907) asks the book
  (choose_item 「どの呪文書を使いますか?」 / "Use which book?"), then get_spell (:319) the spell
  (「(呪文:a-h, '*'で一覧, ESCで中断) どの呪文を唱えますか?」 / "Cast which spell?"), then an aimed
  spell's get_aim_dir.  The command ends at command input; a failure (「呪文をうまく唱えられなかった！」)
  or too little mana (「その呪文を唱えるのに十分なマジックポイントがない。」, over_exert off) is
  read there and named in the operation's outcome (``failed:realm-spell``, which me_powers' floor
  memory counts as a failed use).
* a cast aimed at a cell ``m`` + book + letter + ``@y,x`` (the SENSED_THREAT Teleport Away,
  me_powers ``Context.aim``: a hostile known only by detection is not target_able,
  target/target-preparation.cpp:34-59, so the beam is aimed at a grid whose line passes it):
  get_aim_dir (target/target-getter.cpp:69-100) is answered ``*`` (target_set), then the target
  prompt from its published cursor: ``p`` to the free mode at the player
  (target/target-setter.cpp:323-334), a direction key per grid and ``t`` at the cell, which the free
  mode makes a grid target whatever stands there (:476-490; a grid target is always okay,
  target/target.cpp:32-35).  The answers are the Magic-Eater device walk's
  (me_device_attacks_input ``aim_or_target`` / ``walk_to_goal``), one walk for both menus.  The key is the caster's whatever its reason (an escape read's
  stand-in keeps the ladder's reason, realm_spells.SpellMeans): no other owner composes ``m`` +
  two lowercase letters (the Magic-Eater's keys name the kind in uppercase).
* study ``G`` + book answer + spell letter under realm_spell_book.STUDY_REASON: do_cmd_study (:716)
  asks 「どの本から学びますか?」 / "Study which book?" and get_spell 「どの呪文を学びますか?」 /
  "Study which spell?".  A spell the game will not teach is asked again (「その呪文を学ぶことは
  できません。」): the prompt is closed with ESC.
* browse ``b`` + book answer under realm_spell_book.BROWSE_REASON: do_cmd_browse (:587) asks
  「どの本を読みますか?」 / "Browse which book?", then the list under 「どの呪文を読みますか?」 /
  "Browse which spell?" (``*`` shows it when always_show_list is off); ESC closes it.  With no
  spell learned the game shows the list and waits on 「読める呪文がない。」: ESC.
* an identification ``m`` + book + letter + target (鑑定 / 真・鑑定 in an identification scroll's
  place, realm_spells.identify_means): after the spell, ident_spell / identify_fully
  (spell-kind/spells-perception.cpp:108-175) ask 「どのアイテムを鑑定しますか?」 /
  「どのアイテムを*鑑定*しますか?」 (choose_item with USE_EQUIP | USE_INVEN | USE_FLOOR): the target's
  pack letter, ``-`` for the floor, or ``/`` (to the equipment) then its letter, each at the
  observed question; *Identify*'s pages after it (screen_object) are turned with a space and
  closed with ESC.
* Teleport Level ``m`` + book + letter + ``y`` (realm_spells.teleport_level_means): after the spell,
  realm-sorcery.cpp:313-320 asks input_check 「本当に他の階にテレポートしますか？」 /
  "Are you sure? (Teleport Level)": ``y`` at that observed question.
* Word of Recall ``m`` + book + letter (+ a dungeon letter on the surface,
  realm_spells.recall_means): recall_player (spell-kind/spells-world.cpp:419-460) asks, on the
  surface, choose_dungeon 「どのダンジョンに帰還しますか:」 (the letter, only when the chooser lists
  it, input_executor.recall_destination_listed; else ESC and a refused cast), and on a floor
  shallower than the saved depth 「ここは最深到達階より浅い階です。この階に戻って来ますか？」, which
  the executor answers for every operation (its recall-depth rule): the walk leaves it there.
"""

from dataclasses import dataclass, replace
import re

from hengbot.input_executor import Continuation, ScreenKind, recall_destination_listed
from hengbot.me_device_attacks_input import aim_or_target, walk_to_goal
from hengbot.me_menu import ESC, LIST_CHOICE_KINDS, MagicEaterMenu, owned_item_prompt
from hengbot.realm_spell_book import BROWSE_REASON, STUDY_REASON

CAST_BOOK_PROMPTS = ("どの呪文書を使いますか?", "Use which book?")
STUDY_BOOK_PROMPTS = ("どの本から学びますか?", "Study which book?")
BROWSE_BOOK_PROMPTS = ("どの本を読みますか?", "Browse which book?")
CAST_SPELL_PROMPTS = ("どの呪文を唱えますか?", "Cast which spell?")
STUDY_SPELL_PROMPTS = ("どの呪文を学びますか?", "Study which spell?")
BROWSE_SPELL_PROMPTS = ("どの呪文を読みますか?", "Browse which spell?")
NOTHING_TO_BROWSE = ("読める呪文がない。", "No spells to browse.")
IDENTIFY_PROMPTS = ("どのアイテムを鑑定しますか?", "Identify which item?",
                    "どのアイテムを*鑑定*しますか?", "*Identify* which item?",
                    "すべて鑑定済みです。", "All items are identified.",
                    "すべて*鑑定*済みです。", "All items are *identified*.")
CAST_FAILURES = ("呪文をうまく唱えられなかった！", "You failed to get the spell off!")
CAST_REFUSALS = (
    "その呪文を唱えるのに十分なマジックポイントがない。", "You do not have enough mana to cast this spell.",
    "その本には知っている呪文がない。", "You don't know any spells in that book.",
    "目が見えない！", "You cannot see!",
    # io/input-key-processor.cpp:424-455: a worn anti-magic refuses ``m`` before the book question
    # (realm_spells.anti_magic_worn keeps a known one from being cast; an unknown one lands here).
    "反魔法バリアが魔法を邪魔した！", "An anti-magic shell disrupts your magic!",
    # do_cmd_cast's other refusals before the spell (cmd-action/cmd-spell.cpp:913-1011):
    # cmd_limit_confused (action/action-limited.cpp:47-55), no realm, no book.
    "混乱していてできない！", "You are too confused!",
    "呪文を唱えられない！", "You cannot cast spells!",
    "呪文書がない！", "You have no spell books!",
    # A spell the game cancels after it was chosen costs neither a turn nor mana
    # (cmd-spell.cpp:1121-1125 exe_spell false): Teleport to town below the surface or in the
    # arena (spell-kind/spells-world.cpp:263-271 tele_town), the spell n1-a life-546 cast 16 times
    # on 90F when its key selected [紋様仙術] for [力の魔道書] (2026-12-01).
    "この魔法は地上でしか使えない！", "This spell can only be used on the surface!",
    "この魔法は外でしか使えない！", "This spell can only be used outside!",
)
STUDY_REFUSALS = ("新しい呪文を覚えることはできない！", "You cannot learn any new spells!",
                  "その本には学ぶべき呪文がない。", "You cannot learn any spells in that book.")
TELEPORT_LEVEL_PROMPTS = ("本当に他の階にテレポートしますか？", "Are you sure? (Teleport Level)")
CAST_FAILED = "failed:realm-spell"
CAST_REFUSED = "failed:realm-spell-refused"
STUDY_FAILED = "failed:realm-spell-study"
BROWSE_FAILED = "failed:realm-spell-browse"

_CAST_KEY = re.compile(r"m(?P<book>[a-w])(?P<letter>[a-h])"
                       r"(?:(?P<direction>[1-9])|@(?P<y>\d+),(?P<x>\d+)|(?P<confirm>y)"
                       r"|(?P<target>[a-w]|-|/[a-z]))?")
_STUDY_KEY = re.compile(r"G(?P<book>[a-w])(?P<letter>[a-h])")
_BROWSE_KEY = re.compile(r"b(?P<book>[a-w])")


@dataclass(frozen=True)
class SpellStep(Continuation):
    purpose: str = "cast"           # "cast", "study" or "browse"
    book: str = "a"                 # the book question's answer (slot or @-tag)
    letter: str = "a"               # the spell's place in the book
    target: str = ""                # an identification's item answer ("a", "-", "/b") or a
                                    # surface recall's dungeon letter
    confirm: bool = False           # Teleport Level's input_check, answered ``y``
    goal: tuple[int, int] | None = None   # the cell (y, x) an aimed cast's target cursor walks to
    stage: str = "book"
    attempts: int = 0


def compile_spell(key, owner):
    """(prefix, steps) of a caster's cast, study or browse key, else None."""
    if (match := _STUDY_KEY.fullmatch(key)) is not None and owner == STUDY_REASON:
        return "G", [SpellStep(frozenset(), "", purpose="study", book=match["book"],
                               letter=match["letter"])]
    if (match := _BROWSE_KEY.fullmatch(key)) is not None and owner == BROWSE_REASON:
        return "b", [SpellStep(frozenset(), "", purpose="browse", book=match["book"])]
    if (match := _CAST_KEY.fullmatch(key)) is not None:
        return "m", [SpellStep(frozenset(), match["direction"] or "", purpose="cast",
                               book=match["book"], letter=match["letter"],
                               target=match["target"] or "", confirm=bool(match["confirm"]),
                               goal=(int(match["y"]), int(match["x"]))
                               if match["y"] is not None else None)]
    return None


def _shows(texts, lines) -> bool:
    return any(text in line for text in texts for line in lines)


_BOOK_PROMPTS = {"cast": CAST_BOOK_PROMPTS, "study": STUDY_BOOK_PROMPTS,
                 "browse": BROWSE_BOOK_PROMPTS}
_SPELL_PROMPTS = {"cast": CAST_SPELL_PROMPTS, "study": STUDY_SPELL_PROMPTS,
                  "browse": BROWSE_SPELL_PROMPTS}


def _spell_prompt(step, seen) -> bool:
    return (seen.reading.kind in LIST_CHOICE_KINDS
            and seen.prompt.endswith(_SPELL_PROMPTS[step.purpose]))


class SpellMenu(MagicEaterMenu):
    step_type = SpellStep
    compile = staticmethod(compile_spell)
    terminal_name = "realm-spell"
    stall_limit = 4
    stall_text = "realm spell menu made no progress"
    unexpected_text = "unexpected prompt after a realm spell answer"
    watches_failures = False           # read at command input (``command_ends``)
    unasked_stages = frozenset({"aim", "target", "confirm", "cell"})
    # The cursor walk to an aimed cell takes a key per grid: the device walk's bound
    # (MagicEaterMenu.stall_limit), not the re-asked spell question's.
    walk_stall_limit = MagicEaterMenu.stall_limit

    def stall_bound(self, step):
        return self.walk_stall_limit if step.stage == "cell" else self.stall_limit

    def advance(self, executor, screen, match, deadline, outcome):
        operation = executor.active
        step = (operation.continuations[0] if operation.continuations
                and isinstance(operation.continuations[0], SpellStep) else None)
        if step is None:
            return None
        if match.kind is ScreenKind.CONFIRM and executor._is_recall_depth_confirm(match.feature):
            # Word of Recall on a floor shallower than the saved depth: the executor's own
            # answer for every operation (its recall-depth rule).
            return None
        if (match.kind is ScreenKind.DUNGEON_CHOICE and step.purpose == "cast"
                and step.stage != "target"):
            # A surface recall the key carried no destination for: cancel the chooser
            # (recall_player returns false, no turn passes) and refuse the cast.
            operation.business_outcome = CAST_REFUSED
            return self._post_answer(executor, operation, screen,
                                     replace(step, stage="done", attempts=0), ESC, deadline)
        return super().advance(executor, screen, match, deadline, outcome)

    def _book_stage(self, step, seen, operation):
        owned_item_prompt(seen, _BOOK_PROMPTS[step.purpose], "unowned realm book prompt")
        # The question publishes the pack labels of its first and last admitted book
        # (floor-item-getter.cpp:371-372), but an ``@<command>`` inscription tag is answered first
        # (get_tag) and may lie outside them: realm_spells.book_letter chose the character that
        # selects the book, so it is sent as composed (label_in_view would refuse a tag past the
        # last label, the answer for [力の魔道書] {@md!k} at slot c).
        return step.book, ("list" if step.purpose == "browse" else "spell")

    def _spell_stage(self, step, seen, operation):
        if not _spell_prompt(step, seen) or step.attempts > 0:
            # Asked again: the game would not take the letter (「…ことはできません。」).
            raise ValueError("realm spell refused at its prompt")
        return step.letter, ("aim" if step.keys or step.goal else "confirm" if step.confirm
                             else "target" if step.target else "done")

    def _confirm_stage(self, step, seen, operation):
        if (seen.match is None or seen.match.kind is not ScreenKind.CONFIRM
                or not seen.match.feature.startswith(TELEPORT_LEVEL_PROMPTS)):
            raise ValueError("unowned realm spell confirmation")
        return "y", "done"

    def _aim_stage(self, step, seen, operation):
        return aim_or_target(self, step, seen, operation, "cell")

    def _cell_stage(self, step, seen, operation):
        return walk_to_goal(step, seen, "cell")

    def _target_stage(self, step, seen, operation):
        if seen.match is not None and seen.match.kind is ScreenKind.DUNGEON_CHOICE:
            if not recall_destination_listed(seen.lines, step.target):
                # Never answer a destination the chooser does not list.
                operation.business_outcome = CAST_REFUSED
                return ESC, "done"
            return step.target, "done"
        if seen.reading.kind != "item" or not seen.prompt.endswith(IDENTIFY_PROMPTS):
            raise ValueError("unowned realm spell item prompt")
        if step.target.startswith("/") and step.attempts == 0:
            return "/", "target"                    # to the equipment, the same question
        return step.target[-1], "after"

    def _after_stage(self, step, seen, operation):
        # *Identify*'s pages (screen_object) before command input.
        if seen.reading.kind in {"any_key", "more"} or seen.reading.source == "null":
            return ESC, "after"
        raise ValueError("unexpected screen after a realm spell's target")

    def _list_stage(self, step, seen, operation):
        if seen.reading.kind == "any_key" and seen.prompt.rstrip() in NOTHING_TO_BROWSE:
            return ESC, "done"
        if not _spell_prompt(step, seen):
            raise ValueError("unowned realm spell browse prompt")
        if seen.reading.details.get("list") is False and step.attempts == 0:
            return "*", "list"      # always_show_list off: show it under the same prompt
        return ESC, "done"

    stages = {"book": _book_stage, "spell": _spell_stage, "list": _list_stage,
              "aim": _aim_stage, "cell": _cell_stage, "confirm": _confirm_stage,
              "target": _target_stage, "after": _after_stage}
    ended_stages = frozenset({"done", "after"})

    def command_ends(self, step, seen, operation):
        if step.purpose == "cast":
            if _shows(CAST_FAILURES, seen.lines[:2]):
                operation.business_outcome = CAST_FAILED
            elif _shows(CAST_REFUSALS, seen.lines[:2]) or step.stage in {"book", "spell", "target"}:
                operation.business_outcome = CAST_REFUSED
            elif step.stage in self.unasked_stages:
                operation.business_outcome = CAST_FAILED
        elif step.purpose == "study":
            if _shows(STUDY_REFUSALS, seen.lines[:2]) or step.stage != "done":
                operation.business_outcome = STUDY_FAILED
        elif step.stage != "done":
            operation.business_outcome = BROWSE_FAILED
        return True

    def closes_refused_prompt(self, step, seen, operation):
        if seen.reading.kind in LIST_CHOICE_KINDS or seen.reading.kind == "item":
            operation.business_outcome = {"cast": CAST_REFUSED, "study": STUDY_FAILED}.get(
                step.purpose, BROWSE_FAILED)
            return True
        return False


SPELL_USE = SpellMenu()
