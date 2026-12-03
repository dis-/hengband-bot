r"""Extract tests/fixtures/n1a-546-equip-abandon-1204/.

Source: n1-a life-546's town:blocked:survival:depth_abilities stop of 2026-12-04 02:23:03
(Amberite Rogue Lv50, turn 12363779, build bot-9279c5c02), copied read-only from the viewing
server's incident-captures/20261204-022303-town-blocked-survival-depth_abilities/town-arrival/
(the checkpoint of 02:21:27, turn 12361371; the snapshots left out).  All 168 journal rows are kept.
The capture does not hold the character dump the row-91 'C' command wrote (02:22:14); it is
copied from the life's user/bot_rogue2.txt and kept as character-dump-step91.txt.xz (the replay
writes it after row 91, or the equipment search reads calibration-required and diverges).

    python tests/extract_n1a_546_equip_abandon_1204_fixture.py <capture directory> <bot_rogue2.txt>
"""
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

TARGET = Path(__file__).with_name("fixtures") / "n1a-546-equip-abandon-1204"
ROWS = 168


def main() -> None:
    capture = Path(sys.argv[1])
    extract(capture / "town-arrival", TARGET, ROWS)
    dump = Path(sys.argv[2]).read_bytes()
    (TARGET / "character-dump-step91.txt.xz").write_bytes(lzma.compress(dump))
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
