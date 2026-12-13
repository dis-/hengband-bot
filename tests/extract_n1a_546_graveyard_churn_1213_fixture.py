"""Extract tests/fixtures/n1a-546-graveyard-churn-1213/
(tests/test_n1a_546_graveyard_churn_1213_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, HP 1129, build bot-2cf042dd4), the viewing server's
town-arrival capture ``20261213-142239.189167742-turn20343573`` (14:22:39, turn 20343573), copied
read-only on 2026-12-13 to the main checkout's untracked
``jsonlog/incidents-n1a-546-graveyard-churn-1213/``: back from the Graveyard 68F by recall after the
Staff of *Destruction* ran empty; the coordinator paused the character in town at 14:22, so the
journal holds 2 rows (the game save and ``town:recover``).

Kept: both journal rows and the sidecars the restored policy reads (the large ledgers it does not
read left out, as tests/extract_n1b_454_yeek_stagnation_1213_fixture.py).

    python tests/extract_n1a_546_graveyard_churn_1213_fixture.py [<capture directory>]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-graveyard-churn-1213"
        / "20261213-142239.189167742-turn20343573")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-graveyard-churn-1213"
ROWS = 2
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    visit = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    extract(visit, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
