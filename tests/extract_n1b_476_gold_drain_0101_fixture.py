"""Extract tests/fixtures/n1b-476-gold-drain-0101/ (tests/test_n1b_476_gold_drain_0101_recorded.py).

Source: n1-b life-476 (Warrior-Mage Lv50, build bot-c92c6425f), its incident capture on the viewing
server, ``~/hengbot-soak/n1-b/life-476/incident-captures/20270101-130416-town-blocked-repetition``:

* the town-arrival checkpoint of the last visit (13:03:58-13:04:16, the last row the stop), every
  journal row and every sidecar the replay reads but the two large journals;
* ``boards.jsonl.xz``: the Black Market boards of the capture's snapshot ring at which the recorded
  character bought (the board before each fall of the gold, 10:05-13:04), the lines BOARDS of the
  file given second, unchanged;
* ``pages.jsonl.xz``: the last page each store of town 0 showed in the ring (13:03, the visit's own
  town), the ``town`` 0 lines of the file given third, unchanged;
* ``home.json.xz``: the ring's last Home list (``~9``, turn 15145255), the file given fourth,
  unchanged.

    python tests/extract_n1b_476_gold_drain_0101_fixture.py <town-arrival directory> <boards.jsonl>
        <pages.jsonl> <home.json>
"""
import hashlib
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROWS = 1000  # every row
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})
# The game turns of the boards kept.
BOARDS = ("15036774", "15063241", "15080016", "15082373", "15083399", "15087337")


def main():
    visit, source, shops, home = (Path(argument) for argument in sys.argv[1:5])
    fixture = Path(__file__).with_name("fixtures") / "n1b-476-gold-drain-0101"
    for path in (*sorted(visit.glob("*.*")), source, shops, home):
        if path.is_file():
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    extract(visit, fixture, ROWS, LEFT_OUT)
    kept = [line for line in source.read_bytes().splitlines(True)
            if any(b'"turn":' + turn.encode() in line for turn in BOARDS)]
    (fixture / "boards.jsonl.xz").write_bytes(lzma.compress(b"".join(kept), preset=PRESET))
    here = [line for line in shops.read_bytes().splitlines(True) if line.startswith(b'{"town": 0,')]
    (fixture / "pages.jsonl.xz").write_bytes(lzma.compress(b"".join(here), preset=PRESET))
    (fixture / "home.json.xz").write_bytes(lzma.compress(home.read_bytes(), preset=PRESET))
    print(len(kept), sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
