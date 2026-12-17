"""Freeze n1-e life-014's stand on Yeek cave 11F of 2026-12-17 11:19: the trap beamed off (48,50),
then '5' (warning:blocked-step) at (49,49) until the loop guard.

Source: C:/hengband-backups/state-logs/n1e-014-blocked-step-20261217/ (state.jsonl.gz, and the
decision logs decisions-1115-1119.jsonl.gz and bot-decisions.jsonl.gz of the live slot).

The fixture keeps the player-turn boards of the stand (the clock, health bars and progress
dropped), the recorded decision's reason by turn, and the Magic-Eater power uses the decision logs
show on this floor visit (turn, reason, key, position), from which the test rebuilds the floor's
power memory as the live process held it.

    python tests/extract_n1e_014_blocked_step_1217_fixture.py <state.jsonl.gz> <decisions...>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "n1e-014-blocked-step-1217"
DUNGEON, LEVEL = 2, 11
# The visit's first power use (the new-floor trap detection) and the loop guard's turn.
VISIT_TURN, FIRST_TURN, LAST_TURN = 846700, 848642, 848996
DROPPED = ("clock", "health_bar", "progress", "riding_health_bar")
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    state, decisions = Path(sys.argv[1]), [Path(name) for name in sys.argv[2:]]
    boards = []
    for raw in _rows(state):
        floor = raw.get("floor") or {}
        if (raw.get("type") != "player_turn"
                or (floor.get("dungeon_id"), floor.get("level")) != (DUNGEON, LEVEL)
                or not FIRST_TURN <= raw.get("turn", 0) <= LAST_TURN):
            continue
        for name in DROPPED:
            raw.pop(name, None)
        boards.append(raw)
    reasons, powers = {}, {}
    for path in decisions:
        for row in _rows(path):
            turn = row.get("turn", 0)
            if "decision_sequence" not in row or turn < VISIT_TURN or turn > LAST_TURN:
                continue
            if turn >= FIRST_TURN:
                reasons.setdefault(str(turn), row.get("reason"))
            reason = row.get("reason") or ""
            if reason.startswith("me-power:"):
                position = row.get("position") or {}
                powers[turn] = [turn, reason, row.get("key"), [position.get("y"), position.get("x")]]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1e-014-blocked-step-20261217", "boards": boards, "reasons": reasons,
         "powers": [powers[turn] for turn in sorted(powers)]},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, turns {boards[0]['turn']}-{boards[-1]['turn']}, "
                     f"{len(powers)} power uses\n")


if __name__ == "__main__":
    main()
