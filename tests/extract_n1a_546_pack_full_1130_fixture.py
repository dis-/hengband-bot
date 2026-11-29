"""Extract tests/fixtures/n1a-546-pack-full-1130/.

Source: n1-a life-546's town:blocked:pack-full-no-room stop of 2026-11-30 07:14:28 (Rogue CL44,
build bot-266c42e92), copied read-only from the viewing server's
incident-captures/20261130-071428-town-blocked-pack-full-no-room/town-arrival/ (the checkpoint
of 07:14:03, turn 8154176; the snapshots left out) to the worktree's untracked
.pdca-n1a-546-pack/incident-captures/.

The fixture keeps the checkpoint (``policy.pkl``), all 43 journal rows of the visit (row 42 is
the stop) and the sidecar files (tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_pack_full_1130_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(__file__).resolve().parents[1] / ".pdca-n1a-546-pack"
VISIT = next((SOURCE / "incident-captures").glob("20261130-071428-*")) / "town-arrival"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-pack-full-1130"
ROWS = 43


def main() -> None:
    extract(VISIT, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
