r"""Extract tests/fixtures/n1a-546-weight-halt-1204/.

Source: n1-a life-546's town:blocked:survival:inventory_weight_ready stop of 2026-12-04 12:47:16
(Amberite Rogue Lv50, turn 12449217, build bot-ca28e3a36), copied read-only from the viewing
server's incident-captures/20261204-124716-town-blocked-survival-inventory_weight_ready/town-arrival/
(the checkpoint of 12:45:50, turn 12447812; the snapshots left out).  All 181 journal rows are kept
(the last is the stop).  The capture does not hold the character dump the row-109 'C' command wrote
(12:46:45); it is copied from the life's user/bot_rogue2.txt (written then, the bot halted after it)
and kept as character-dump-step109.txt.xz (the replay writes it after row 109, or the equipment
search reads calibration-required and diverges at row 116).

    python tests/extract_n1a_546_weight_halt_1204_fixture.py <capture directory> <bot_rogue2.txt>
"""
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

TARGET = Path(__file__).with_name("fixtures") / "n1a-546-weight-halt-1204"
ROWS = 181


def main() -> None:
    capture = Path(sys.argv[1])
    extract(capture / "town-arrival", TARGET, ROWS)
    dump = Path(sys.argv[2]).read_bytes()
    (TARGET / "character-dump-step109.txt.xz").write_bytes(lzma.compress(dump))
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
