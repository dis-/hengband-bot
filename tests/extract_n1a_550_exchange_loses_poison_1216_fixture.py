"""Extract tests/fixtures/n1a-550-exchange-loses-poison-1216/ (tests/test_n1a_550_exchange_loses_poison_1216_recorded.py).

Source: the stop capture of n1-a life-550 (Amberite Chaos Warrior Lv40, build bot-16b144fcb)
``C:/hengband-backups/captures-n1a-550-1216/20261216-162413-town-blocked-supply-load-retained-depth-abilities``.
Its ``town-arrival/`` was copied read-only from the server's incident capture
(``n1-a/life-550/incident-captures/20261216-162410-town-blocked-supply-load-retained-depth_abilities``):
the policy pickled before the visit's first decision (18789) and the journal of decisions
18789-19118 (it stopped at its cap; ``journal-truncated.json``).

Kept:

* ``policy.pkl.xz`` -- the arrival checkpoint;
* ``sidecars.json.xz`` -- its runtime files, the four growing journals left out (the loadout
  report, the equipment and purchase-source journals, the Home disposal history: read only by
  their writers);
* ``boards.json.xz`` -- ``swap``: journal row 245's inputs (decision 19034, the board outside a
  store just before the Home swap; the Home list the visit read is the arrival's);
  ``stop``: the capture's state.jsonl line 55 (decision 19254, the stop board) and line 28 (the
  Home page of decision 19240: its *鑑定*の巻物 row is the ware the stop's record named, store 4).

    python tests/extract_n1a_550_exchange_loses_poison_1216_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

import tests  # noqa: F401
from tests.support.town_arrival_fixture import PRESET, extract

CAPTURE = Path("C:/hengband-backups/captures-n1a-550-1216/"
               "20261216-162413-town-blocked-supply-load-retained-depth-abilities")
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-exchange-loses-poison-1216"
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})
SWAP_ROW = 245
STOP_LINE, SHELF_LINE = 55, 28


def main():
    visit = CAPTURE / "town-arrival"
    extract(visit, TARGET, 0, LEFT_OUT)
    (TARGET / "journal.jsonl.xz").unlink()
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    state = [line for line in gzip.decompress((CAPTURE / "state.jsonl.gz").read_bytes())
             .decode("utf-8").splitlines() if line.strip()]
    boards = {"swap": {"row": SWAP_ROW, "decision_sequence": rows[SWAP_ROW]["decision_sequence"],
                       "inputs": rows[SWAP_ROW]["inputs"]},
              "stop": state[STOP_LINE - 1], "shelf": state[SHELF_LINE - 1]}
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(boards, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    for path in sorted(TARGET.iterdir()):
        print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main()
