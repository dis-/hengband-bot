"""Extract tests/fixtures/n1b-424-q34-reward-1129/ (tests/test_n1b_424_q34_reward_1129_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater CL15; build 7aa824728), copied read-only from the viewing
server (``~/hengbot-soak/n1-b/life-424/jsonlog/town-arrival``) to
C:/hengband-backups/pdca/captures/n1b-424-q34-reward-1129/:

  town-arrival/20261129-173925.998104507-turn867114/
                          the checkpoint of the process restarted after the first stop (17:39:25):
                          Q34 completed (status 2) and unreported, the pack 1450 against the limit
                          1350; its 22 journal rows end on ``town:blocked:quest-reward-first`` (row 21)

Kept: every journal row (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_424_q34_reward_1129_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-424-q34-reward-1129/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-q34-reward-1129"
ROWS = 22


def main():
    extract(ROOT / "20261129-173925.998104507-turn867114", FIXTURE, ROWS,
            frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
