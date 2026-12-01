r"""Extract tests/fixtures/n1b-426-weapon-ready-halt-1201/.

Source: n1-b life-426's town:blocked:survival:combat_weapon_ready stop of 2026-12-01 23:29:22
(Klackon Magic-Eater Lv5, build bot-b81affe60, turn 154738), copied read-only from the viewing
server's incident-captures/20261201-232922-town-blocked-survival-combat_weapon_ready/town-arrival/
(the checkpoint of 23:29:04, turn 152770; the snapshots left out) to
C:\hengband-backups\pdca\captures\weapon-ready-halt-1201\, with the character dump the server
held (user/bot_klackon.txt of 23:30:09, written by the restarted process: the visit's own dump of
23:29:07 was overwritten; the sheet's calibration fields are the same character's).

    python tests/extract_n1b_426_weapon_ready_halt_1201_fixture.py [capture directory]
"""
import gzip
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\weapon-ready-halt-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1b-426-weapon-ready-halt-1201"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-232922-*")) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, TARGET, rows)
    (TARGET / "character-dump.txt.xz").write_bytes(
        lzma.compress((source / "user" / "bot_klackon.txt").read_bytes(), preset=PRESET))
    print(rows, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
