r"""Extract tests/fixtures/n1a-546-equip-recover-1201/.

Source: n1-a life-546's town:blocked:survival:depth_abilities stop of 2026-12-02 00:55:41 (Rogue
Lv50, build bot-d9bb3658b, turn 10815772: the process resumed on the board of the 23:48:00 stop),
copied read-only from the viewing server's incident-captures/20261202-005541-town-blocked-survival-
depth_abilities/town-arrival/ (the checkpoint of 00:55:08, turn 10815573; the snapshots left out)
to C:\hengband-backups\pdca\captures\equip-recover-1201\, with the character dump the game wrote
for the visit's ``C`` dump (user/bot_rogue2.txt of 00:55:13).

    python tests/extract_n1a_546_equip_recover_1201_fixture.py [capture directory]
"""
import gzip
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\equip-recover-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-equip-recover-1201"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261202-005541-*")) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, TARGET, rows)
    (TARGET / "character-dump.txt.xz").write_bytes(
        lzma.compress((source / "user" / "bot_rogue2.txt").read_bytes(), preset=PRESET))
    print(rows, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
