"""Extract tests/fixtures/n1b-423-90f-churn-1129/ (tests/test_n1b_423_90f_churn_1129_recorded.py).

Source: n1-b life-423 (Klackon Magic-Eater CL41, HP 741, worn speed +14; Angband's saved recall
depth 90) on hengband.net, the rolling town-arrival checkpoint
``jsonlog/town-arrival/20261129-142113.443861736-turn7404317`` copied read-only to
C:/hengband-backups/pdca/captures/n1b-423-90f-churn-1129/town-arrival/: the town board of the
last one-floor 90F dive of the churn (14:20:05-14:21:13, kept 4 items, 18 emergency *Destruction*
decisions).  Row 102 read Word of Recall to Angband (``rga``, town:recall-to-angband).

Kept: the first 103 journal rows (the loadout report left out, as the other town-arrival fixtures).

    python tests/extract_n1b_423_90f_churn_1129_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-423-90f-churn-1129/town-arrival/"
            "20261129-142113.443861736-turn7404317")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-90f-churn-1129"
ROWS = 103


def main():
    extract(ROOT, FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
