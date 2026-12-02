"""Extract tests/fixtures/n1c-228-speed-ring-1203/.

Source: n1-c life-228's town-arrival checkpoint of the visit that began
2026-12-03 02:49:15 (turn 37309211; Zombie Magic-Eater Lv50, +12 permanent
speed, home from 90F, 170 owned equipment items, six Rings of Speed in the
Home), copied read-only from the viewing server to
C:/hengband-backups/pdca/captures/speed-ring-wait-1203/: journal rows 0-1
(row 0 runs the equipment optimizer on the full catalog).  The loadout report
(an append-only log the policy only writes) is left out.

    PYTHONPATH="src;tests" python tests/extract_n1c_228_speed_ring_1203_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/captures/speed-ring-wait-1203/"
             "20261203-024915.241226999-turn37309211")
TARGET = Path(__file__).with_name("fixtures") / "n1c-228-speed-ring-1203"


if __name__ == "__main__":
    extract(VISIT, TARGET, 2, frozenset({"_loadout_report_path"}))
    print(sorted(path.name for path in TARGET.iterdir()))
