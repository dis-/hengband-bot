"""Extract tests/fixtures/n1a-546-melee-finale-1205/ (tests/test_melee_finale_1205_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, Sorcery, Angband recall depth 86), 2026-12-05, a
read-only copy in C:/hengband-backups/pdca/captures/melee-finale-1205/:

  town-arrival-12767104/   the town-arrival checkpoint ``jsonlog/town-arrival/
                           20261205-111157.438743456-turn12767104`` (11:11:57, Angwil): the
                           Home census of 238 stacks (28 *Healing*, 4 Life, 39 *Destruction*
                           scrolls, 5 Runes of Protection, the resist-curse pieces 紙甲『天上の光』,
                           ドラゴン・ブーツ, ★センゲル王の金属帽子 ...), the worn set of the live
                           board (テレパシーのアミュレット, ☆ヤヴァンナ, ★管子のヘヴィ・クロスボウ)

Kept: the checkpoint's first 4 journal rows; the equipment and purchase-source journals and the
loadout report left out (record only, 4.5 MB each).

    python tests/extract_n1a_546_melee_finale_1205_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/captures/melee-finale-1205")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
ROWS = 4
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path"})


def main():
    extract(ROOT / "town-arrival-12767104", FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
