"""Extract tests/fixtures/n1b-450-opening-release-1211/ (tests/test_n1b_450_opening_release_1211_recorded.py).

Source: n1-b life-450 (Mindflayer Magic-Eater, build bot-17c6b11a8), the viewing server's
``~/hengbot-soak/n1-b/life-450/jsonlog/snapshots/snapshots-20261210-222830-ce1a2d.jsonl.gz`` (the
board stream of 21:58-22:28), read-only on 2026-12-11.  The four boards whose recorded decision was
``ranged:throw-torch`` after the Q34 reward (bot-decisions.jsonl.1): turns 572217 and 572266 (22:17:44,
7F, keys ``vn6`` and ``vn4``), 572870 (22:17:47, 8F, ``vn6``) and 574523 (22:17:53, 10F, ``vn8``),
copied to the worktree's untracked
``jsonlog/incidents-n1b-450-opening-release-1211/snapshots-throw-torch.jsonl``.

Kept: the four raw board lines as they are, xz-compressed.

    python tests/extract_n1b_450_opening_release_1211_fixture.py
"""
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET

SOURCE = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1b-450-opening-release-1211"
          / "snapshots-throw-torch.jsonl")
TARGET = Path(__file__).with_name("fixtures") / "n1b-450-opening-release-1211"


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    (TARGET / "throw-torch-boards.jsonl.xz").write_bytes(lzma.compress(SOURCE.read_bytes(), preset=PRESET))


if __name__ == "__main__":
    main()
