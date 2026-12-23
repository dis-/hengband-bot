"""Extract tests/fixtures/n1a-550-food-short-1223/ (tests/test_n1a_550_food_short_1223_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50, build bot-6d9667e47), the town-arrival
checkpoint of the 2026-12-23 11:30:28 return (turn 17416992, decision 77166 before it), the visit
that stopped at 11:30:48 on town:blocked:survival:food_ready (decision 77185).  Read-only copy of
the server's ``~/hengbot-soak/n1-a/life-550/jsonlog/town-arrival/20261223-113028.103783758-turn17416992``
in C:/hengband-backups/state-logs/n1a-550-food-short-soldout-20261223/town-arrival/, beside the stop
capture ``captures/20261223-113054-town-blocked-survival-food-ready``:

  journal.jsonl.gz  sha256 9d1560b60d910a498f1e228a4f9d8f6668e0ae16a5cb5a3d926f3f749fa88836
  policy.pkl        sha256 44adc5c1c3f9ca4a32f54ab145d14fc28b8d1a865a63b6b4f3913c8853d81e7f
  sidecars.json     sha256 c09062bed789786e29c6024c8a2015391aabf176d357ae17db72e03ec90c6074

Kept: all 19 journal rows (decisions 77167-77185; row 16 the General Store's page, row 18 the
stop) and every copied sidecar.  ``pages.json.xz``: the last first page (page_top 0) each store
other than the Home showed in the rows' inputs and boards, by store type, for the simulated rest
of the visit (tests/support/town_visit_sim.py).

    python tests/extract_n1a_550_food_short_1223_fixture.py <directory holding town-arrival/>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-food-short-1223"
VISIT = "20261223-113028.103783758-turn17416992"
HOME = 7


def main() -> None:
    visit = Path(sys.argv[1]) / "town-arrival" / VISIT
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    extract(visit, FIXTURE, len(rows))
    pages = {}
    for row in rows:
        for line in [*row["inputs"], row["line"]]:
            board = json.loads(line) if line else {}
            store = board.get("store")
            if store and store["store_type"] != HOME and not store.get("page_top"):
                pages[str(store["store_type"])] = store
    (FIXTURE / "pages.json.xz").write_bytes(lzma.compress(
        json.dumps(pages, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(len(rows), sorted(pages), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
