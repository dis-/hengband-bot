"""Extract tests/fixtures/n1a-550-finale-supplies-stop-1229/ (tests/test_n1a_550_finale_supplies_stop_1229_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-ac331add7), the town-arrival checkpoint kept by the
viewing server's incident capture ``~/hengbot-soak/n1-a/life-550/incident-captures/
20261229-125118-town-blocked-finale-supplies-short-healing,resistance,teleport-not-due-1-0/town-arrival``
(back in town 2026-12-29 12:51:12; the visit stopped at 12:51:18).

Kept: every journal row and every sidecar, and the first page each store other than the Home showed
in the same town two minutes later (the resumed bot's visit
``jsonlog/town-arrival/20261229-125319.826222920-turn25961597``; ``pages.json.xz``, for
tests/support/town_visit_sim.py).  Prints the sha256 of each source file read.

    python tests/extract_n1a_550_finale_supplies_stop_1229_fixture.py <the checkpoint directory> <visit after>

With one directory, tests/fixtures/n1a-550-finale-supplies-no-leg-1229/: the checkpoint of ``.../
20261229-134319-town-blocked-finale-supplies-short-healing,resistance,teleport-no-leg/town-arrival``
(build bot-162675fb1), every journal row and sidecar.
"""
import gzip
import hashlib
import json
import lzma
import sys
from pathlib import Path

import tests  # noqa: F401 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract

HOME = 7


def main():
    if len(sys.argv) == 2:
        extract(Path(sys.argv[1]),
                Path(__file__).with_name("fixtures") / "n1a-550-finale-supplies-no-leg-1229", None)
        return
    visit, after = map(Path, sys.argv[1:3])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-finale-supplies-stop-1229"
    for path in [*sorted(visit.glob("*.*")), after / "journal.jsonl.gz"]:
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, None)
    pages = {}
    with gzip.open(after / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for text in stream:
            row = json.loads(text)
            for line in [*row["inputs"], row["line"]]:
                store = (json.loads(line) if line else {}).get("store")
                if store and store["store_type"] != HOME and not store.get("page_top"):
                    pages.setdefault(str(store["store_type"]), store)
    (fixture / "pages.json.xz").write_bytes(lzma.compress(
        json.dumps(pages, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
