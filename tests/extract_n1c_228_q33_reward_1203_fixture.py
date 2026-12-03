"""Extract tests/fixtures/n1c-228-q33-reward-1203/.

Source: n1-c life-228's town-arrival checkpoint of the visit that began
2026-12-03 13:02:46 (turn 41901872; Zombie Magic-Eater Lv50, permanent +25 from
two Rings of Speed (+10, +11) and ★ワーウィンドル, home from Angband 90F+, feet
ドラゴン・ブーツ [5,+17] {r毒}, Q32 rewarded and Q33 untaken), copied read-only from
the viewing server to C:/hengband-backups/pdca/captures/q33-reward-value-1203/n1c-228/:
journal rows 0-7 (the visit's first decisions: the gear search, then the
fixed-quest head with the reward path).  The loadout report (an append-only log the policy only writes)
is left out.

    PYTHONPATH="src;tests" python tests/extract_n1c_228_q33_reward_1203_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/captures/q33-reward-value-1203/n1c-228/"
             "20261203-130246.651434790-turn41901872")
TARGET = Path(__file__).with_name("fixtures") / "n1c-228-q33-reward-1203"


if __name__ == "__main__":
    extract(VISIT, TARGET, 8, frozenset({"_loadout_report_path"}))
    print(sorted(path.name for path in TARGET.iterdir()))
