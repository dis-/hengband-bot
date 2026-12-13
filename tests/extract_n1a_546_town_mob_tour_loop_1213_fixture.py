"""Extract tests/fixtures/n1a-546-town-mob-tour-loop-1213/
(tests/test_n1a_546_town_mob_tour_loop_1213_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 17.1M gold, build bot-b4975b095), the viewing server's
town-arrival capture ``20261213-121251.143090954-turn20245923`` (12:12:51, turn 20245923), copied
read-only on 2026-12-13 to the main checkout's untracked
``jsonlog/incidents-n1a-546-town-mob-tour-loop-1213/``.  Its journal (decisions 7687-7999) walks the
town end's forced departure: the Tower recharge, the Black Market tour's inn leg to town 0, and from
row 165 (decision 7852, 12:14:21) ``town:kill-mob-approach`` '3' at (51,72) and
``town:cross-town-bm-tour:travel-0`` '7' at (52,73) in turn, beside a sleeping あてどなくふらつく商人
(race 16) at (53,74).

Kept: the first ``ROWS`` journal rows (the loop's first boards included), the large ledgers the
restored policy does not read left out.

    python tests/extract_n1a_546_town_mob_tour_loop_1213_fixture.py [<capture directory>]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-town-mob-tour-loop-1213"
        / "20261213-121251.143090954-turn20245923")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-town-mob-tour-loop-1213"
ROWS = 172
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    visit = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    extract(visit, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
