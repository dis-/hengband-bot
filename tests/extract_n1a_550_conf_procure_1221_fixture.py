"""Extract the n1-a life-550 town boards of the 2026-12-21 12:46:14 stop.

Source: the stop's capture (state.jsonl.gz, C:/hengband-backups/state-logs/
n1a-550-resist-conf-20261221/n1a550conf2.tgz).  All 33 lines are the town boards in order, turns
14272826..14273015 (the restart at 12:45:55, the Home pages, the Alchemist's and the Black
Market's pages, the stop town:blocked:survival:depth_abilities on the last line).
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-conf-procure-1221" / "boards.json.xz"


def main(state_jsonl_gz: str) -> None:
    with gzip.open(state_jsonl_gz, "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False).encode("utf-8")))


if __name__ == "__main__":
    main(sys.argv[1])
