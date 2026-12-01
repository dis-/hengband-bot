r"""Extract tests/fixtures/n1a-546-destination-79-1201/.

Source: n1-a life-546's town:blocked:depth-gate:destination-79:missing-destruction,resist_pois stop
of 2026-12-01 23:48:00 (Rogue Lv50, build bot-ce70b04e7, turn 10815573), copied read-only from the
viewing server's incident-captures/20261201-234800-town-blocked-depth-gate-destination-79-missing-
destruction,resist_pois/town-arrival/ (the checkpoint of 23:47:39, turn 10815372; the snapshots
left out) to C:\hengband-backups\pdca\captures\destination-79-1201\, with the character dump the
server held (user/bot_rogue2.txt of 23:40:45, the visit before).

    python tests/extract_n1a_546_destination_79_1201_fixture.py [capture directory]
"""
import gzip
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\destination-79-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-destination-79-1201"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-234800-*")) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, TARGET, rows)
    (TARGET / "character-dump.txt.xz").write_bytes(
        lzma.compress((source / "user" / "bot_rogue2.txt").read_bytes(), preset=PRESET))
    print(rows, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
