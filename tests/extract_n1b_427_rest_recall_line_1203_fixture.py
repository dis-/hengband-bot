r"""Extract tests/fixtures/n1b-427-rest-recall-line-1203/.

Source: n1-b life-427's town:blocked:repetition stop of 2026-12-03 22:34:13 (Klackon Magic-Eater
Lv43, turn 10755913, build bot-aaf7a44c4), copied read-only from the viewing server's
incident-captures/20261203-223412-town-blocked-repetition/town-arrival/ (the checkpoint of
22:34:03, turn 10755602; the snapshots left out) to
C:\hengband-backups\pdca\captures\town-rest-repetition-1203\town-arrival\.  All 15 journal rows
are kept.

    python tests/extract_n1b_427_rest_recall_line_1203_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\town-rest-repetition-1203")
TARGET = Path(__file__).with_name("fixtures") / "n1b-427-rest-recall-line-1203"
ROWS = 15


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    extract(source / "town-arrival", TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
