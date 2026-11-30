"""Extract tests/fixtures/n1a-546-weight-ready-1130/.

Source: n1-a life-546's town:blocked:survival:inventory_weight_ready stop of 2026-11-30 08:51:41
(Amberite Rogue CL44, build bot-abb87f815), copied read-only from the viewing server's
incident-captures/20261130-085141-town-blocked-survival-inventory_weight_ready/town-arrival/ (the
checkpoint of 08:51:10, turn 8303535; the snapshots left out) to the worktree's untracked
.pdca-n1a-546/incident-captures/.

The fixture keeps the checkpoint (``policy.pkl``), the whole visit's 37 journal rows (the town
end's mining cycle for the Cure Critical Wounds stockout on row 23, the shovel's Home take on row
28, the weight halt on row 36) and the sidecar files (tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_weight_ready_1130_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(__file__).resolve().parents[1] / ".pdca-n1a-546"
VISIT = next((SOURCE / "incident-captures").glob("20261130-085141-*")) / "town-arrival"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-weight-ready-1130"
ROWS = 37


def main() -> None:
    extract(VISIT, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
