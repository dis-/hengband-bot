"""Extract tests/fixtures/stuck-circle-edge-1224/ (tests/test_stuck_circle_edge_1224_recorded.py).

Source: two of n1-c life-249's kept 80F+ floors (hengbot.deep_floor_checkpoint), copied read-only
from the viewing server's ``jsonlog/deep-floor/`` on 2026-12-25 to
``C:/hengband-backups/pdca/deep-explore-efficiency-1224/df/n1-c/``: the floor's first-board policy
checkpoint and its journal up to the ``stuck:deep-recall`` read (``CASES``: visit, rows).  Left
out: the sidecars the floor's decisions do not read (``LEFT_OUT``).

    python tests/extract_stuck_circle_edge_1224_fixture.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import extract  # noqa: E402

SOURCE = Path("C:/hengband-backups/pdca/deep-explore-efficiency-1224/df/n1-c")
CASES = {"no-goal": ("20261224-210549.267447242-turn8101771", 3),
         "no-route": ("20261224-223207.049684515-turn8263571", 10)}
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path"})
FIXTURE = Path(__file__).with_name("fixtures") / "stuck-circle-edge-1224"


def main() -> None:
    for case, (visit, rows) in CASES.items():
        extract(SOURCE / visit, FIXTURE / case, rows, LEFT_OUT)


if __name__ == "__main__":
    main()
