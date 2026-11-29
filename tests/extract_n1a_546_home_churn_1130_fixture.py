"""Extract tests/fixtures/n1a-546-home-churn-1130/.

Source: n1-a life-546's town:blocked:stage-deadline:equipment stop of 2026-11-30 03:42:57 (Rogue
CL43, build bot-ff61a4685), copied read-only from the viewing server's
incident-captures/20261130-034257-town-blocked-stage-deadline-equipment/town-arrival/ (the
checkpoint of 03:40:13, turn 7901787; the snapshots left out) to the worktree's untracked
.pdca-n1a-546/incident-captures/.

The fixture keeps the checkpoint (``policy.pkl``), the visit's first 180 journal rows (the Black
Market's Speed and Healing over the carry cap, rows 150-151, deposited on row 154; the two
Potion of Resistance round trips, rows 159-178) and the sidecar files
(tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_home_churn_1130_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(__file__).resolve().parents[1] / ".pdca-n1a-546"
VISIT = next((SOURCE / "incident-captures").glob("20261130-034257-*")) / "town-arrival"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-home-churn-1130"
ROWS = 180


def main() -> None:
    extract(VISIT, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
