"""Extract tests/fixtures/n1a-546-exchange-room-sale-1213/
(tests/test_n1a_546_exchange_room_sale_1213_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 16.0M gold, profile ``{"name": "free-a",
"sell_surplus_artifacts": true}``, build bot-8b3955274), the viewing server's incident capture
``~/hengbot-soak/n1-a/life-546/incident-captures/
20261213-010426-town-blocked-angband-exchange-pack-retained/``, copied read-only on 2026-12-13 to
the main checkout's untracked ``jsonlog/incidents-n1a-546-exchange-1213/``:

  town-arrival/   27 journal rows (arrival turn 19990881, 01:03:56): back from the Mountain 45F by
                  recall with the pack 23/23 and the Home 240/240; one sale at the Magic shop
                  (row 5), Rations and Word of Recall bought, and row 26 stops
                  town:blocked:angband-exchange-pack-retained (pack-space-required:2) with two
                  room-sale pieces carried (器用さの指輪 (+3), 焼棄の青龍刀).

Kept: every journal row (the large ledgers the restored policy does not read left out), and
``boards.json.xz`` (as tests/extract_n1a_546_staff_acquire_1211_fixture.py): for each town the
journal entered, the latest page of each store and the first board the town showed.

    python tests/extract_n1a_546_exchange_room_sale_1213_fixture.py [<incident directory>]
"""
import json
import lzma
import sys
from pathlib import Path

from extract_n1a_546_staff_acquire_1211_fixture import _boards
from support.town_arrival_fixture import PRESET, extract

ROOT = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-exchange-1213"
        / "20261213-010426-town-blocked-angband-exchange-pack-retained")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-exchange-room-sale-1213"
ROWS = 27
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    visit = root / "town-arrival"
    extract(visit, FIXTURE, ROWS, LEFT_OUT)
    (FIXTURE / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        _boards(visit), ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
