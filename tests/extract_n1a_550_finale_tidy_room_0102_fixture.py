"""Extract tests/fixtures/n1a-550-finale-tidy-room-0102/
(tests/test_n1a_550_finale_tidy_room_0102_recorded.py).

Source: n1-a life-550 (Chaos Warrior Lv50, build bot-25e3c00f1), the ``town-arrival`` directory of the
capture ``20270102-042831-town-blocked-finale-prep-stopped-check-tidy-pack-short-3`` (kept under
C:/hengband-backups/pdca/finale-tidy-room-0102/capture): the town visit of 2027-01-02
04:27:45-04:28:31, stopped as ``town:blocked:finale-prep-stopped:check:tidy-pack-short:3``.

Kept: every sidecar and the whole journal, and the character dump (``character-dump.txt.xz``: the
life's user/bot_rogue2.txt, copied read-only after the stop).  The journal holds no dump file and the
arrival's copy is the older one, so without it row 14 on has no calibration.  The game wrote this one
for row 55's dump, over row 13's; the calibrations of both dumps and of the arrival are the same.
Prints the sha256 of each source file read.

    python tests/extract_n1a_550_finale_tidy_room_0102_fixture.py <the town-arrival directory> <the dump>
"""
import hashlib
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROWS = 60


def main():
    visit, dump = Path(sys.argv[1]), Path(sys.argv[2])
    fixture = Path(__file__).with_name("fixtures") / "n1a-550-finale-tidy-room-0102"
    for path in (*sorted(visit.glob("*.*")), dump):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS)
    (fixture / "character-dump.txt.xz").write_bytes(lzma.compress(dump.read_bytes(), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
