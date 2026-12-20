"""Freeze n1-d life-015's last boards of 2026-12-20 (turns 7975011-7975730): the return from the
dungeon and the town visit that stopped on town:blocked:survival:food_ready at 23:37:44.

Source: the stop capture C:/hengband-backups/state-logs/n1d-015-food-ready-20261220/n1d015f.tgz
(captures/20261220-233747-town-blocked-survival-food-ready, build bot-aff89baa7), extracted; the
directory is the argument.

The fixture keeps every board of the capture's state.jsonl (the clock, health bars and progress
dropped), the live decisions (bot-decisions.jsonl: sequence, turn, reason, key) and one live memory
of the stop's policy-state.json: the Magic-Eater's absorbed powers (``_me_staff_sequence.absorbed``).

    python -I tests/extract_n1d_015_split_staple_1220_fixture.py <capture directory>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "n1d-015-split-staple-1220"
DROPPED = ("clock", "health_bar", "progress", "riding_health_bar")
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def main():
    source = Path(sys.argv[1])
    boards = []
    for raw in _lines(source / "state.jsonl.gz"):
        for name in DROPPED:
            raw.pop(name, None)
        boards.append(raw)
    decisions = [[row.get("decision_sequence"), row.get("turn"), row.get("reason"), row.get("key")]
                 for row in _lines(source / "bot-decisions.jsonl.gz")]
    with gzip.open(source / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    case = {"source": "n1d-015-food-ready-20261220", "boards": boards, "decisions": decisions,
            "absorbed": state["_me_staff_sequence"]["absorbed"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "case.json.xz").write_bytes(lzma.compress(json.dumps(
        case, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, turns {boards[0]['turn']}-{boards[-1]['turn']}\n")


if __name__ == "__main__":
    main()
