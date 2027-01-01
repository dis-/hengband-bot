"""Extract tests/fixtures/n1c-259-me-staff-shop-tug-0101/ (tests/test_n1c_259_me_staff_shop_tug_0101_recorded.py).

Source: n1-c life-259 (Zombie Magic-Eater Lv50, build bot-bf793610d), the town-arrival checkpoint of
its incident capture on the viewing server, ``~/hengbot-soak/n1-c/life-259/incident-captures/``
20270101-185734-quest-blocked-me-staff (the visit 18:54:40-18:57:34).

Kept: the journal rows up to the 17th step of the alternation (``ROWS``; the stop is row 352) and
every sidecar the replay reads; the two large journals (equipment, purchase sources) and the loadout
report are left out.  ``calibration-after.json.xz`` is the life's
``jsonlog/character-calibration.json`` as the visit's first decision (the character dump) left it,
copied beside the capture.  Prints the sha256 of each source file read.

    python tests/extract_n1c_259_me_staff_shop_tug_0101_fixture.py <the capture directory>
"""
import hashlib
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROWS = 200
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path", "_loadout_report_path"})


def main():
    capture = Path(sys.argv[1])
    visit = capture / "town-arrival"
    calibration = capture / "character-calibration.json"
    fixture = Path(__file__).with_name("fixtures") / "n1c-259-me-staff-shop-tug-0101"
    for path in (*sorted(path for path in visit.glob("*.*") if path.is_file()), calibration):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS, LEFT_OUT)
    (fixture / "calibration-after.json.xz").write_bytes(
        lzma.compress(calibration.read_bytes(), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
