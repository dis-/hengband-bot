"""Freeze n1-d life-017's Quest 33 stop: the lure walking to the cats locked in their room.

Source: n1-d life-017 (Magic-Eater Lv47, HP 998), stopped by ``loop-detected`` on the quest floor
[0,45,33] at 2026-12-22 11:40:21.  The capture was copied to
C:/hengband-backups/state-logs/n1d-017-q33-lure-walk-20261222/n1d017q33.tgz
(captures/20261222-114021-loop-detected/):

 * ``state.jsonl.gz``: the last 75 player-turn boards (turns 4743319-4743556);
 * ``bot-decisions.jsonl.gz``: the last 121 decisions;
 * ``policy-state.json.gz``: the checkpoint of the policy (11:40:09: the shown device lists
   ``_me_device_lists`` and the Quest 33 navigator summary ``quest_navigators``).

Kept: every board, every decision's (turn, reason, key, position, hp), the device lists and the
navigator summary.  Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1d_017_q33_lure_walk_1222_fixture.py <capture-dir>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "n1d-017-q33-lure-walk-1222"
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
    case = {"source": "20261222-114021-loop-detected", "boards": boards,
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
