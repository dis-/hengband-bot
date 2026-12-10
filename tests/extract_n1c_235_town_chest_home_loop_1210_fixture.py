"""Extract tests/fixtures/n1c-235-town-chest-home-loop-1210/ (tests/test_n1c_235_town_chest_home_loop_1210_recorded.py).

Source: n1-c life-235 (Zombie Magic-Eater Lv34, build bot-f759953d9), copied read-only from the
viewing server's ``~/hengbot-soak/n1-c/life-235/`` on 2026-12-10 to the worktree's untracked
``jsonlog/incidents-n1c-235-1210/``:

- ``cap/town-arrival/``: the town-arrival checkpoint of 12:05:06 (turn 2452699, the Outpost,
  ``jsonlog/town-arrival/20261210-120506.422695984-turn2452699``) and its 48 journal rows (the
  save and the dump, the *Identify* uses, the chest's drop, search and disarm, the forgiven
  owner retirement, and the 24 steps of equipment-transaction:approach-home up to the
  loop-detected stop of 12:06:19);
- ``character-calibration.json``: ``jsonlog/character-calibration.json`` as the live dump of
  row 1 wrote it (12:05:14).  The calibration the checkpoint carries is stale on the arrival board
  (visible-stat-key) and the replay writes no dump file, so the test adopts this one after row 1
  as the live bot did.

Kept: the checkpoint, the journal and the sidecars (tests/support/town_arrival_fixture.extract),
and ``calibration.json.xz``.

    python tests/extract_n1c_235_town_chest_home_loop_1210_fixture.py
"""
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1c-235-1210"
VISIT = SOURCE / "cap" / "town-arrival"
TARGET = Path(__file__).with_name("fixtures") / "n1c-235-town-chest-home-loop-1210"
ROWS = 48
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})


def main() -> None:
    extract(VISIT, TARGET, ROWS, left_out=LEFT_OUT)
    (TARGET / "calibration.json.xz").write_bytes(lzma.compress(
        (SOURCE / "character-calibration.json").read_bytes(), preset=PRESET))


if __name__ == "__main__":
    main()
