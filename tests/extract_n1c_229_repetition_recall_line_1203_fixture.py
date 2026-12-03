r"""Extract tests/fixtures/n1c-229-repetition-recall-line-1203/.

Source: n1-c life-229's town:blocked:repetition stop of 2026-12-03 23:34:30 (Zombie Magic-Eater
Lv39, turn 3491828, build bot-aaf7a44c4), copied read-only from the viewing server's
incident-captures/20261203-233430-town-blocked-repetition/town-arrival/ (the checkpoint of
23:34:26, turn 3491528; the snapshots left out) to
C:\hengband-backups\pdca\captures\n1c-229-repetition-1203\town-arrival\.  All 11 journal rows
are kept.

    python tests/extract_n1c_229_repetition_recall_line_1203_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1c-229-repetition-1203")
TARGET = Path(__file__).with_name("fixtures") / "n1c-229-repetition-recall-line-1203"
ROWS = 11


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    extract(source / "town-arrival", TARGET, ROWS)
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
