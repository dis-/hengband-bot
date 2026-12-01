r"""Extract tests/fixtures/n1a-546-equip-atomic-1201/.

Source: n1-a life-546's livelock-exhausted stop of 2026-12-02 03:01:42 (Rogue Lv50, build
bot-34ac38f76, turn 10819229), copied read-only from the viewing server's incident-captures/
20261202-030141-livelock-exhausted/town-arrival/ (the checkpoint of 03:01:26, turn 10819211; the
snapshots left out) to C:\hengband-backups\pdca\captures\n1a-546-equip-atomic-1201\.

    python tests/extract_n1a_546_equip_atomic_1201_fixture.py [capture directory]
"""
import gzip
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1a-546-equip-atomic-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-equip-atomic-1201"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261202-030141-*")) / "town-arrival"
    rows = len(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines())
    extract(visit, TARGET, rows)
    print(rows, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
