"""Freeze n1-c life-245's Quest 33 stop: the holds for the hiding fire ants, set back by every shot.

Source: n1-c life-245 (Zombie Magic-Eater Lv46, HP 982) on the viewing server, stopped by the watcher
with ``stall:floor-dwell:quest-strategy:hold`` on the quest floor [0,45,33] at 2026-12-21 10:23:19.
The capture was copied to C:/hengband-backups/state-logs/n1c-245-q33-hold-20261221/n1c245q33.tgz
(captures/20261221-102319-stall-floor-dwell-quest-strategy-hold/):

 * ``state.jsonl.gz``: the last 60 player-turn boards (turns 4626656-4626873), the queens dead;
 * ``bot-decisions.jsonl.gz``: the last 77 decisions;
 * ``policy-state.json.gz``: the checkpoint of the policy (10:23:00: the shown device lists
   ``_me_device_lists`` and the Quest 33 navigator summary ``quest_navigators``).

Kept: every board, every decision's (turn, reason, key, position, hp), the device lists and the
navigator summary.  Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1c_245_q33_hold_1221_fixture.py <capture-dir>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "n1c-245-q33-hold-1221"
QUEST = 33
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    root = Path(sys.argv[1])
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST]
    decisions = [{"turn": row["turn"], "reason": row["reason"], "key": row["key"],
                  "position": [row["position"]["y"], row["position"]["x"]], "hp": row["player"]["hp"]}
                 for row in _rows(root / "bot-decisions.jsonl.gz")]
    with gzip.open(root / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    case = {"source": "20261221-102319-stall-floor-dwell-quest-strategy-hold", "boards": boards,
            "decisions": decisions, "me_device_lists": state["state"]["_me_device_lists"],
            "navigator": state["quest_navigators"][str(QUEST)], "created_at": state["created_at"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "case.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(boards)} boards, {len(decisions)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
