"""Extract tests/fixtures/n1b-472-holder-released-1226/ (tests/test_n1b_472_holder_released_1226_recorded.py).

Source: n1-b life-472 (server ~/hengbot-soak/n1-b/life-472, build bot-2b5dd9bf0), read-only copies
in C:/hengband-backups/pdca/holder-released-nokey-1226/jsonlog/town-arrival/:

* ``20261226-121217.067976330-turn10276794``: the town arrival of 12:12:17 and the whole visit's
  journal (17 rows, decisions 33757-33773); row 16 is the stop,
  ``ownership:holder-released:equipment-txn`` with no key.
* ``20261226-121435.466323255-turn10277487``: the visit of the process started again on the same
  board; its rows 6-24 are the boards that followed the key ``7`` posted on the stop's board
  (rows 0-4 are the new process's own list reads, row 5 the stop's board).

Kept: every row of the first journal, the loadout report left out, as the other town-arrival
fixtures; ``after.jsonl.xz`` holds the second journal's rows 6-24.

    python tests/extract_n1b_472_holder_released_1226_fixture.py
"""
import gzip
import lzma
from pathlib import Path

from support.town_arrival_fixture import JOURNAL_FILE, PRESET, extract

ROOT = Path("C:/hengband-backups/pdca/holder-released-nokey-1226/jsonlog/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-holder-released-1226"
ROWS = 17
AFTER = slice(6, 25)


def main():
    extract(ROOT / "20261226-121217.067976330-turn10276794", FIXTURE, ROWS,
            frozenset({"_loadout_report_path"}))
    rows = gzip.decompress(
        (ROOT / "20261226-121435.466323255-turn10277487" / JOURNAL_FILE).read_bytes()
    ).splitlines(True)
    (FIXTURE / "after.jsonl.xz").write_bytes(lzma.compress(b"".join(rows[AFTER]), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
