r"""Extract tests/fixtures/n1a-546-equipment-home-terminal-1201/.

Source: n1-a life-546's equipment-transaction:home-route-repeat-terminal stop of 2026-12-01
17:37:31 (Rogue Lv50, build bot-26dd025c4, turn 10713805), copied read-only from the viewing
server's incident-captures/20261201-173731-equipment-transaction-home-route-repeat-terminal/
town-arrival/ (the checkpoint of 17:36:37, turn 10712024; the snapshots left out) to
C:\hengband-backups\pdca\captures\home-full-root-1201\.

The fixture keeps the checkpoint (``policy.pkl``), all 107 journal rows of the visit (the first
town's work, rows 0-61; the second town's boot swap refused by the full Home, rows 62-67; the
full-Home relief, rows 86-101; the stop, row 106), the sidecar files
(tests/support/town_arrival_fixture.extract) and the character dump the game wrote for the visit's
departure ``C`` dump (decision row 50, journal step 48: the server's user/bot_rogue2.txt of
17:37:02, the last dump of the life; without it the calibration stays pending and the optimizer
never plans the boot swap).

    python tests/extract_n1a_546_equipment_home_terminal_1201_fixture.py [capture directory]
"""
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\home-full-root-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-equipment-home-terminal-1201"
ROWS = 107
DUMP_FILE = "character-dump-step48.txt.xz"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-173731-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    dump = source / "incident-captures" / "bot_rogue2-row50-173702.txt"
    (TARGET / DUMP_FILE).write_bytes(lzma.compress(dump.read_bytes(), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
