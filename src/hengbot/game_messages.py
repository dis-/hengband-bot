"""The game's message lines the bot reads, spelled once.

Kill lines (monster/monster-damage.cpp show_kill_message, and
MonraceDefinition::get_died_message for 「…は死んだ。」/「…を倒した。」 and the explosions):

* 「…を殺した。」 / "You have killed …." -- a monster the player does not see;
* 「…を葬り去った。」 / "You have slain …." -- a living monster;
* 「…を倒した。」 / "You have destroyed …." -- a non-living one (also get_died_message);
* 「…は死んだ。」 / "… dies." -- get_died_message (shots, spells);
* 「…は爆発して死んだ。」 / "… explodes and dies." and 「…は爆発して粉々になった。」 /
  "… explodes into tiny shreds." -- get_died_message of an explodable race
  (system/monrace/monrace-definition.cpp:213-216), printed for it instead of the lines above
  (monster-damage.cpp:274-291 show_explosion_message).

Each kill line may follow 「せっかくだから」 / "Because it's time, " (is_echizen).
A module that reads only some of them names the ones it reads.

Death notes: other deaths the game prints after the victim's name (monster-damage.cpp
show_kill_message prints a non-empty note as name + note): the player's auras
(combat/aura-counterattack.cpp), the projections' own death notes (effect/effect-monster-*.cpp
note_dies) and a kill by another monster (melee/melee-postprocess.cpp:149-154).  n1-c life-208
(2026-11-15, turn 3965900): 「幽体ティラノサウルスは灰の山になった。」 -- the fire aura killed the
spectral tyrannosaurus.

``killed`` is the one parser of these lines: every reader of "which monster did this line say
died" asks it (scripts/kill_line_lint.py fails on a kill phrase spelled outside this module).

The repeat mark: a line the game prints right after the same line is not added again; the
history's last line gets 「 <xN>」 (view/display-messages.cpp message_add and message_str).  A
board's ``messages`` are the lines new since the previous board (bot-json-output.cpp
make_recent_messages_json): a new line once, and, when no line was added but the last line's
counter went up, that last line again with its new 「 <xN>」.  So 「燃えるような閃光が発生した！ <x2>」
on a board is a flash printed after the board that showed the first: a reader asking "did this
board show the line" reads it as fresh, and a line is shown again only when it was printed again.
The counter is the run's total, not the new ones: a reader that counts occurrences and saw the
same line last on the previous board counts N minus the N shown there.  When the repeated line is
followed by a different line before the next board, only the new lines are sent and the repeat is
not shown at all (make_recent_messages_json counts added lines only).  A reader that is asked
twice about one board (the same turn and the same messages) tells it by that pair, as the counting
readers do.

``line_text`` strips the mark, ``repeats`` reads it and ``shows`` asks "does this board show line
X"; every exact reading of a board's line (``in`` a set of lines, ``==``, ``endswith``, a
``fullmatch``) goes through them (scripts/message_line_lint.py fails on one that does not, and on
a repeat mark spelled outside this module).
"""

from __future__ import annotations

import re

KILL_LINE_DIED = "は死んだ。"
KILL_LINE_SLAIN = "を葬り去った。"
KILL_LINE_DESTROYED = "を倒した。"
KILL_LINE_KILLED = "を殺した。"
KILL_LINE_EXPLODED = "は爆発して死んだ。"
KILL_LINE_SHREDDED = "は爆発して粉々になった。"
# Every Japanese kill line, as q2_kill_credit and quest25_battle read them.
KILL_LINES = (KILL_LINE_DIED, KILL_LINE_SLAIN, KILL_LINE_DESTROYED, KILL_LINE_KILLED,
              KILL_LINE_EXPLODED, KILL_LINE_SHREDDED)
KILL_LINES_EN = ("You have slain ", "You have destroyed ", "You have killed ")
# get_died_message in English (the victim's name first).
DIED_LINES_EN = (" dies.", " is destroyed.", " explodes and dies.", " explodes into tiny shreds.")
ECHIZEN_PREFIX = "せっかくだから"
ECHIZEN_PREFIX_EN = "Because it's time, "
DEATH_NOTES = (
    "は灰の山になった。", "は燃え殻の山になった。", "は凍りついた。", "はズタズタになった。", "は倒れた。",
    "はドロドロに溶けた！", "は蒸発した！", "は観測されなくなった。", "は消えてしまった。", "は消滅してしまった。",
    "は深淵に堕ちてしまった。", "は光を受けてしぼんでしまった！", "の精神は崩壊し、肉体は抜け殻となった。",
    "は破壊された。", "は殺された。",
)
DEATH_NOTES_EN = (
    " turns into a pile of ash.", " turns into a pile of cinders.", " was frozen.", " is torn to pieces.",
    " dissolves!", " evaporates!", "'s wave function collapses.", " has disappeared.",
    " has vanished.", " has fallen into the abyss.", " shrivels away in the light!",
    " collapses, a mindless husk.", " is killed.",
)
_REPEAT = re.compile(r" <x([1-9]\d*)>$")


def line_text(message) -> str:
    """The line without the game's repeat mark (「 <xN>」, the module docstring)."""
    message = str(message)
    repeat = _REPEAT.search(message)
    return message if repeat is None else message[:repeat.start()]


def repeats(message) -> int:
    """How many times the line was printed in a row (N of 「 <xN>」, 1 without the mark)."""
    repeat = _REPEAT.search(str(message))
    return 1 if repeat is None else int(repeat.group(1))


def shows(messages, lines) -> bool:
    """One of ``messages`` (a board's) is one of ``lines``, its repeat mark aside."""
    return any(line_text(message) in lines for message in messages or ())


def _without_article(name: str) -> str:
    return name.removeprefix("the ").removeprefix("The ")


def killed(message: str) -> tuple[str, int] | None:
    """(victim's name, times) of a kill line or death note, else None.

    ``times`` is the game's 「 <xN>」 counter of a line repeated on one board.  An unseen victim
    comes back as the game names it (何か / it): the caller decides what that names.
    """
    times = repeats(message)
    message = line_text(message)
    for prefix in (ECHIZEN_PREFIX, ECHIZEN_PREFIX_EN):
        message = message.removeprefix(prefix)
    # The longer endings first: 「は爆発して死んだ。」 does not end in 「は死んだ。」, but keep it exact.
    for line in sorted(KILL_LINES + DEATH_NOTES, key=len, reverse=True):
        if message.endswith(line):
            return message[:-len(line)], times
    for line in KILL_LINES_EN:
        if message.lower().startswith(line.lower()) and message.endswith("."):
            return _without_article(message[len(line):-1]), times
    for line in sorted(DIED_LINES_EN + DEATH_NOTES_EN, key=len, reverse=True):
        if message.endswith(line):
            return _without_article(message[:-len(line)]), times
    return None
