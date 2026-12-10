"""Extract tests/fixtures/n1a-546-bm-tour-live-1210/n1a-546-2156/.

Source: n1-a life-546's town-arrival checkpoint of 2026-12-10 21:56:25 (Rogue Lv50, turn
19,150,661, about 13.98M gold, no Staff of *Destruction*; build bot-9d069e9e9), copied read-only
from the viewing server (``~/hengbot-soak/n1-a/life-546/jsonlog/town-arrival/
20261210-215625.257341245-turn19150661``) to the worktree's untracked ``.scratch-live/``.
All 36 journal rows are kept: the Outpost's visit, the Black Market tour's inn legs to towns 1,
2 and 3 (rows 7-8, 17-18, 27-28) with none of their Black Markets entered, and the recall read
in town 3 (row 34).

    python tests/extract_n1a_546_bm_tour_live_1210_fixture.py [<visit directory>]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path(__file__).resolve().parents[1] / ".scratch-live" / "20261210-215625.257341245-turn19150661"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-bm-tour-live-1210" / "n1a-546-2156"
ROWS = 36


def main() -> None:
    extract(Path(sys.argv[1]) if len(sys.argv) > 1 else VISIT, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
