"""Extract tests/fixtures/n1b-476-food-stop-1229/ (tests/test_n1b_476_food_stop_1229_recorded.py).

Sources (n1-b life-476, Warrior-Mage Lv34, build bot-162675fb1, the viewing server):

* ``~/hengbot-soak/n1-b/life-476/jsonlog/town-arrival/20261229-141006.635422336-turn4328014``: back in
  town 2026-12-29 14:10:06, stopped at 14:10:50.  Kept: every journal row and every sidecar.
* the capture ``20261229-125412-town-blocked-survival-food-ready`` (its visit's checkpoint was
  rotated away): the General Store's page at turn 3917034, one row of ``state.jsonl.gz``.

Prints the sha256 of each source file read.

    python tests/extract_n1b_476_food_stop_1229_fixture.py <the checkpoint directory> <the capture>
"""
import gzip
import hashlib
import json
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import extract


def main():
    visit, capture = Path(sys.argv[1]), Path(sys.argv[2])
    fixture = Path(__file__).with_name("fixtures") / "n1b-476-food-stop-1229"
    for path in [*sorted(visit.glob("*.*")), capture / "state.jsonl.gz"]:
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, None)
    page = None
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            if row.get("turn") == 3917034 and (row.get("store") or {}).get("store_type") == 0:
                page = line
    (fixture / "general-store-1254.json.xz").write_bytes(lzma.compress(page.encode("utf-8")))
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
