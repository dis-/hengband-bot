"""Extract tests/fixtures/n1a-550-lost-armour-1217/ (tests/test_n1a_550_lost_armour_1217_recorded.py).

Source: the stop capture of n1-a life-550 (Amberite Chaos Warrior Lv43, build bot-095e0a105)
``C:/hengband-backups/captures-n1a-550-1216/20261217-015508-town-blocked-survival-depth-abilities``.
Its ``town-arrival/`` was copied read-only from the server's incident capture
(``n1-a/life-550/incident-captures/20261217-015503-town-blocked-survival-depth_abilities``): the
policy pickled before the restarted process's first decision and the journal of its 21 decisions
(0-20, the stop).  ``after-dump-0154/bot_rogue2.txt`` is the character dump the game wrote for the
journal's decision 12 (``periodic:character-dump``), copied read-only from the server
(``n1-a/life-550/user/bot_rogue2.txt``, 2026-12-17 01:54:33, the last dump before the stop: n1-a
stayed stopped after it).

Kept:

* ``policy.pkl.xz``, ``journal.jsonl.xz`` (all 21 rows), ``sidecars.json.xz`` -- the arrival
  checkpoint, the growing journals left out (the loadout report, the equipment and
  purchase-source journals, the Home disposal history: read only by their writers);
* ``dump-0154.txt.xz`` -- the dump decision 12 read.

    python tests/extract_n1a_550_lost_armour_1217_fixture.py
"""
import lzma
from pathlib import Path

import tests  # noqa: F401
from tests.support.town_arrival_fixture import PRESET, extract

CAPTURE = Path("C:/hengband-backups/captures-n1a-550-1216/"
               "20261217-015508-town-blocked-survival-depth-abilities")
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-lost-armour-1217"
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})
ROWS = 21


def main():
    extract(CAPTURE / "town-arrival", TARGET, ROWS, LEFT_OUT)
    (TARGET / "dump-0154.txt.xz").write_bytes(lzma.compress(
        (CAPTURE / "after-dump-0154" / "bot_rogue2.txt").read_bytes(), preset=PRESET))
    for path in sorted(TARGET.iterdir()):
        print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main()
