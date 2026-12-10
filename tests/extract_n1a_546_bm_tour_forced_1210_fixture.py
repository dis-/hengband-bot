"""Extract tests/fixtures/n1a-546-bm-tour-forced-1210/n1a-546-1946/.

Source: n1-a life-546's town-arrival checkpoint of 2026-12-10 19:46:49 (Rogue Lv50, turn
19,072,193, 13.9M gold, no Staff of *Destruction* carried or at Home), copied read-only from
the viewing server (``~/hengbot-soak/n1-a/life-546/jsonlog/town-arrival/
20261210-194649.735265562-turn19072193``) to the worktree's untracked ``.scratch-1210/``.
All 33 journal rows are kept: the return from the Mountain 45F, the visit, the town end's
forced departure (row 31, ``town:repetition-depart:recall``) and the recall countdown.

    python tests/extract_n1a_546_bm_tour_forced_1210_fixture.py [<visit directory>]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path(__file__).resolve().parents[1] / ".scratch-1210" / "20261210-194649.735265562-turn19072193"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-bm-tour-forced-1210" / "n1a-546-1946"
ROWS = 33


def main() -> None:
    extract(Path(sys.argv[1]) if len(sys.argv) > 1 else VISIT, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
