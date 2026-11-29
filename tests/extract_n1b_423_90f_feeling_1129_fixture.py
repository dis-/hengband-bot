"""Extract tests/fixtures/n1b-423-90f-feeling-1129/ (tests/test_n1b_423_90f_feeling_1129_recorded.py).

Source: n1-b life-423 (Klackon Magic-Eater CL41, HP 741, worn speed +14, the speed ceiling 90F) on
hengband.net, copied read-only to C:/hengband-backups/pdca/captures/ring-hunt-feeling-skip-removal-1129/:

- the rolling town-arrival checkpoint ``jsonlog/town-arrival/20261129-152505.999113168-turn8301463``
  (all 27 journal rows: the town visit up to the Word of Recall to Angband and its wait, turn
  8350276);
- the player-turn boards of the snapshot log ``jsonlog/snapshots/snapshots-current.jsonl.gz`` after
  it up to the next town arrival (turns 8350521-8351689): the Angband 90F floor of 15:25:14-15:25:43
  JST, whose known feeling became 8 at 8351255 (live: ``return:seek-loot``) and which read Word of
  Recall at 8351418 (``rf``, ``return:recall``, trigger explored-dead-end-floor, 98 open frontiers).

    python tests/extract_n1b_423_90f_feeling_1129_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

CAPTURE = Path("C:/hengband-backups/pdca/captures/ring-hunt-feeling-skip-removal-1129")
ROOT = CAPTURE / "town-arrival" / "20261129-152505.999113168-turn8301463"
BOARDS = CAPTURE / "n1b-423-90f-152514.jsonl.gz"
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-90f-feeling-1129"
ROWS = 27


def main():
    extract(ROOT, FIXTURE, ROWS, frozenset({"_loadout_report_path"}))
    rows = []
    for line in gzip.open(BOARDS, "rt", encoding="utf-8"):
        if line.strip() and json.loads(line).get("type") == "player_turn":
            rows.append(line if line.endswith("\n") else line + "\n")
    (FIXTURE / "boards.jsonl.xz").write_bytes(lzma.compress("".join(rows).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()), len(rows))


if __name__ == "__main__":
    main()
