"""Freeze n1-e life-021's Quest 33 stop: powerful shots at the Father Dagons through their pen's wall.

Source: n1-e life-021 (Magic-Eater Lv46, HP 959, build bot-2efc0b0a6) on the viewing server, stopped by the
watcher with ``stall:floor-dwell:ranged:magic-eater-powerful`` on the quest floor [0,45,33] at
2026-12-20 05:17 and again at 05:53.  The 05:53 capture was copied to
C:/hengband-backups/pdca/n1e-021-q33-dwell/c0553/:

 * ``state.jsonl.gz``: the last 67 player-turn boards (turns 4748851-4749522), all on [5,45];
 * ``bot-decisions.jsonl.gz``: the last 186 decisions (turns 4747671-4749506);
 * ``policy-state.json.gz``: the checkpoint of the policy (the shown device lists ``_me_device_lists``
   and the Quest 33 navigator summary ``quest_navigators``).

Kept: the first ``BOARDS`` boards, every decision's (turn, reason, key, position), the device lists and the
navigator summary.  Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1e_021_q33_walled_firing_1220_fixture.py [capture-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/pdca/n1e-021-q33-dwell/c0553")
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-021-q33-walled-firing-1220"
QUEST = 33
BOARDS = 8
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURE
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST][:BOARDS]
    decisions = [{"turn": row["turn"], "reason": row["reason"], "key": row["key"],
                  "position": [row["position"]["y"], row["position"]["x"]], "hp": row["player"]["hp"]}
                 for row in _rows(root / "bot-decisions.jsonl.gz")]
    with gzip.open(root / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    case = {"source": "20261220-055329-stall-floor-dwell-ranged-magic-eater-powerful", "boards": boards,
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
