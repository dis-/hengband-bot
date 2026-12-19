"""Freeze n1-b life-461's last Angband 88F boards of 2026-12-19 (turns 4846728-4847365): the five
wall-digging sounds before 『破壊スル者』 killed it.

Source: the stop capture C:/hengband-backups/state-logs/n1b-461-88f-death-20261219/n1b461-death.tgz
(captures/20261219-170309-exit-no-marker), extracted; the directory is the argument.

The fixture keeps every board of the capture's state.jsonl (the clock, health bars and progress
dropped), the live decision of each turn (bot-decisions.jsonl: turn, reason, key), and two live
memories of the stop's policy-state.json: the Magic-Eater's shown device lists
(``_me_device_lists``, the rod list last shown at 4846665, before every board asked) and the floor
memory of the absorbed powers' uses (``_me_power_floor``).

    python tests/extract_digging_sound_1219_fixture.py <capture directory>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "digging-sound-1219"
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
    decisions = [[row.get("turn"), row.get("reason"), row.get("key")]
                 for row in _lines(source / "bot-decisions.jsonl.gz")]
    with gzip.open(source / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    case = {"source": "n1b-461-88f-death-20261219", "boards": boards, "decisions": decisions,
            "me_device_lists": state["_me_device_lists"], "me_power_floor": state["_me_power_floor"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "case.json.xz").write_bytes(lzma.compress(json.dumps(
        case, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, turns {boards[0]['turn']}-{boards[-1]['turn']}\n")


if __name__ == "__main__":
    main()
