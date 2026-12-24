"""Extract tests/fixtures/n1c-249-me-staff-blocked-1224/
(tests/test_n1c_249_me_staff_blocked_1224_recorded.py).

Source: n1-c life-249 (Zombie Magic-Eater Lv39, build bot-ea5302717), a read-only copy of the
life's ``jsonlog/town-arrival/20261224-103023.670920359-turn6547884/`` on the viewing server, the
visit that ended in quest:blocked:me-staff at 10:32:50.

Kept: the arrival policy, every sidecar and the first 69 journal rows: up to the staff sequence's
first step beside the inn.  ``calibration-after.json.xz`` is the life's
``jsonlog/character-calibration.json`` as the visit's first decision (the character dump) left it.
Prints the sha256 of each source file read.

    python tests/extract_n1c_249_me_staff_blocked_1224_fixture.py
"""
import hashlib
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

LIVE = Path("C:/hengband-backups/pdca/n1c-249-me-staff-blocked-1224/live")
VISIT = LIVE / "town-arrival" / "20261224-103023.670920359-turn6547884"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-249-me-staff-blocked-1224"
ROWS = 69


def main():
    calibration = LIVE / "character-calibration.json"
    for path in (*sorted(path for path in VISIT.glob("*.*") if path.is_file()), calibration):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(VISIT, FIXTURE, ROWS)
    (FIXTURE / "calibration-after.json.xz").write_bytes(
        lzma.compress(calibration.read_bytes(), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
