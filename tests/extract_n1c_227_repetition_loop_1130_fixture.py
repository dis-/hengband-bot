"""Extract tests/fixtures/n1c-227-repetition-loop-1130/.

Source: n1-c life-227's loop-detected stop of 2026-11-30 07:33:49 (Zombie Magic-Eater CL9, build
bot-95b58fae3), copied read-only from the viewing server's
incident-captures/20261130-073349-loop-detected/town-arrival/ (the checkpoint of 07:33:15, turn
496743; the snapshots left out) to the worktree's untracked .pdca-n1c-227/incident-captures/.

The fixture keeps the checkpoint (``policy.pkl``), the whole visit's 173 journal rows (the shovel
shelved on row 3, the digger take queued and refused as a round trip on rows 95-110, the forced
departure's walk-in and the alternation on the entrance, rows 112-172) and the sidecar files
(tests/support/town_arrival_fixture.extract).

    python tests/extract_n1c_227_repetition_loop_1130_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(__file__).resolve().parents[1] / ".pdca-n1c-227"
VISIT = next((SOURCE / "incident-captures").glob("20261130-073349-*")) / "town-arrival"
TARGET = Path(__file__).with_name("fixtures") / "n1c-227-repetition-loop-1130"
ROWS = 173


def main() -> None:
    extract(VISIT, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
