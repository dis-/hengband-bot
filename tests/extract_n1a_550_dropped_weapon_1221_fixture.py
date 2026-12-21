"""Extract the n1-a life-550 Angband 94F boards of the 2026-12-21 11:44:49 stop.

Source: the stop's capture (state.jsonl.gz, C:/hengband-backups/state-logs/
n1a-550-resist-conf-20261221/n1a550conf.tgz).  Lines 0..73 are the 94F boards in order (74..93 the town boards up to the stop, turn 14272350), turns
14271576..14271786: line 67 (turn 14271779) is the board where ``stuck:walled-off-wield-digger``
took the main hand's Ringil off with 22 of 23 pack slots used, line 71 (turn 14271786) the board
where it took the Cutlass 『破凰』 (the only confusion resistance) off a full pack.
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

LAST_LINE = 93
OUT = Path(__file__).with_name("fixtures") / "n1a-550-dropped-weapon-1221" / "boards.json.xz"


def main(state_jsonl_gz: str) -> None:
    rows = []
    with gzip.open(state_jsonl_gz, "rt", encoding="utf-8") as stream:
        for index, line in enumerate(stream):
            if index > LAST_LINE:
                break
            rows.append(json.loads(line))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False).encode("utf-8")))


if __name__ == "__main__":
    main(sys.argv[1])
