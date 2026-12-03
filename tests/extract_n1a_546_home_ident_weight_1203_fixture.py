r"""Extract tests/fixtures/n1a-546-home-ident-weight-1203/.

Source: n1-a life-546's town:blocked:stage-deadline:home stop of 2026-12-03 08:21:57 (Rogue Lv50,
turn 12076536, build bot-ad3f12ba4), copied read-only from the viewing server's
incident-captures/20261203-082155-town-blocked-stage-deadline-home/town-arrival/ (the checkpoint of
08:20:31, turn 12074652; the snapshots left out).  All 249 journal rows are kept, and the character
calibration the live process derived from the visit's dump at row 128 (jsonlog/character-calibration.json
at the stop, observed turn 12075471) is kept as ``calibration-after-dump.json``: the dump file itself
is not captured, so a replay adopts it after row 128 as the live process did.

    python tests/extract_n1a_546_home_ident_weight_1203_fixture.py <capture directory> <calibration json>
"""
import shutil
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

TARGET = Path(__file__).with_name("fixtures") / "n1a-546-home-ident-weight-1203"
ROWS = 249


def main() -> None:
    capture, calibration = Path(sys.argv[1]), Path(sys.argv[2])
    extract(capture / "town-arrival", TARGET, ROWS)
    shutil.copyfile(calibration, TARGET / "calibration-after-dump.json")
    print(ROWS, sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
