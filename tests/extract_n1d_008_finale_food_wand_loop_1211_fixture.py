"""Extract tests/fixtures/n1d-008-finale-food-wand-loop-1211/ (tests/test_n1d_008_finale_food_wand_loop_1211_recorded.py).

Source: n1-d life-008 (Zombie Magic-Eater Lv49), copied read-only from the viewing server's
``~/hengbot-soak/n1-d/life-008/`` on 2026-12-11 to the worktree's untracked
``jsonlog/incidents-n1d-008-1211/``:

- ``town-arrival/``: the town-arrival checkpoint of 20:17:07 (turn 5873051, decision 73417,
  ``jsonlog/town-arrival/20261211-201707.230976143-turn5873051``) and its 171 journal rows (the
  save, the *Identify* uses, the equipment transaction, the sales, the finale preparation's
  supplies takes, and the food step's drop / inscribe / pick-up rounds against the Home deposit up
  to the ``town:blocked:stage-deadline:home`` stop of 20:18:28).

Kept: the checkpoint, the journal and the sidecars (tests/support/town_arrival_fixture.extract);
the large journals the replay does not read are left out.

    python tests/extract_n1d_008_finale_food_wand_loop_1211_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1d-008-1211"
VISIT = SOURCE / "town-arrival"
TARGET = Path(__file__).with_name("fixtures") / "n1d-008-finale-food-wand-loop-1211"
ROWS = 171
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})


def main() -> None:
    extract(VISIT, TARGET, ROWS, left_out=LEFT_OUT)


if __name__ == "__main__":
    main()
