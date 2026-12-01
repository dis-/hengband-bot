r"""Extract tests/fixtures/n1a-546-food-ready-halt-1201/.

Source: n1-a life-546's town:blocked:survival:food_ready stop of 2026-12-01 22:22:43 (Rogue Lv50,
build bot-418f10bf4, turn 10808385), copied read-only from the viewing server's
incident-captures/20261201-222243-town-blocked-survival-food_ready/town-arrival/ (the checkpoint of
22:20:18, turn 10806991; the snapshots left out) to
C:\hengband-backups\pdca\capturesood-ready-halt-1201\, with the character dump the game wrote
for the visit's last ``C`` dump (the server's user/bot_rogue2.txt of 22:22:34).

The fixture keeps the checkpoint (``policy.pkl``), every journal row of the visit, the sidecar
files (tests/support/town_arrival_fixture.extract) and the dump (``character-dump.txt.xz``).

    python tests/extract_n1a_546_food_ready_halt_1201_fixture.py [capture directory]
"""
import gzip
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\food-ready-halt-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-food-ready-halt-1201"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-222243-*")) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, TARGET, rows)
    (TARGET / "character-dump.txt.xz").write_bytes(
        lzma.compress((source / "user" / "bot_rogue2.txt").read_bytes(), preset=PRESET))
    print(rows, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
