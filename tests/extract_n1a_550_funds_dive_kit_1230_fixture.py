"""Extract tests/fixtures/n1a-550-funds-dive-kit-1230/ (tests/test_n1a_550_funds_dive_kit_1230_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-2826e92d9), the town-arrival checkpoint kept on
the viewing server as ``~/hengbot-soak/_tmp/a550-orc-keep/20261230-184358.929982080-turn37767761``
(back in town 2026-12-30 18:43:58 from the Gold Mine 80F; it left for the Orc cave 23F).

Kept: every sidecar, and the whole journal but its last row (the recall's countdown).  Prints the
sha256 of each source file read.

    python tests/extract_n1a_550_funds_dive_kit_1230_fixture.py <the checkpoint directory>
"""
import hashlib
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROWS = 74


def main():
    visit = Path(sys.argv[1])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-funds-dive-kit-1230"
    for path in sorted(visit.glob("*.*")):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
