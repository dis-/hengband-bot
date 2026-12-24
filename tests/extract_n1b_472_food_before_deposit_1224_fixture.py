"""Extract tests/fixtures/n1b-472-food-before-deposit-1224/
(tests/test_n1b_472_food_before_deposit_1224_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv29, build bot-ea5302717), the town-arrival
checkpoint of the 2026-12-24 09:53:18 return (turn 3493796), the visit that stopped at 09:53:32 on
town:blocked:survival:food_ready (decision 8078).  Read-only copy of the server's
``~/hengbot-soak/n1-b/life-472/jsonlog/town-arrival`` and ``captures`` in
C:/hengband-backups/state-logs/n1b-472-food-ready-20261224/:

  town-arrival/20261224-095318.978582707-turn3493796/
    journal.jsonl.gz  sha256 5b042286ab1278870877388d0eda9a6aae346e13096c2a1960a8c69cde162e7b
    policy.pkl        sha256 062a0d6b045ed50e65e339f58f030665d675c6aaf72d903139ff82abaaf4b7f2
    sidecars.json     sha256 376fbca573740e30d3329a270c9659724a3bb18dc8aa754a035f546a3479406e
  home-list-visit/ (the 08:28:12 return of the same life)
    journal.jsonl.gz  sha256 bc3f7c01446595fa48dca432de034291b2809e2efe4bdc1f4f6e998c7e3c49c5

Kept: all 22 journal rows and every copied sidecar.  ``rest.json.xz``: ``pages``, the last first
page each store but the Home showed in the rows, and ``home``, the last Home list (``~9``) the
08:28 visit read, for the simulated visit (tests/support/town_visit_sim.py).

    python tests/extract_n1b_472_food_before_deposit_1224_fixture.py <the directory above>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-food-before-deposit-1224"
VISIT = "20261224-095318.978582707-turn3493796"
HOME = 7


def _rows(visit: Path) -> list[dict]:
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _boards(rows):
    for row in rows:
        for line in [*row["inputs"], row["line"]]:
            if line:
                yield json.loads(line)


def main() -> None:
    root = Path(sys.argv[1])
    visit = root / "town-arrival" / VISIT
    rows = _rows(visit)
    extract(visit, FIXTURE, len(rows))
    pages, home = {}, None
    for board in _boards(rows):
        store = board.get("store")
        if store and store["store_type"] != HOME and not store.get("page_top"):
            pages[str(store["store_type"])] = store
    for answer in _boards(_rows(root / "home-list-visit")):
        if answer.get("type") == "knowledge" and "items" in answer["knowledge"]:
            home = answer
    (FIXTURE / "rest.json.xz").write_bytes(lzma.compress(
        json.dumps({"pages": pages, "home": home}, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(len(rows), sorted(pages), len(home["knowledge"]["items"]),
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
