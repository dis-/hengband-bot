"""Extract tests/fixtures/n1a-550-serpent-storm-share-0102/state.jsonl.gz
(tests/test_n1a_550_serpent_storm_share_0102_recorded.py).

Source: the boards of n1-a life-550's 100F fight of 2026-12-30 22:41:33-22:43:12 (turns 38010411 to
38012669, 1004 player turns and 74 spell lists), cut from the viewing server's snapshot ring that
night; the ring has rotated since.  Its decisions are kept in the server's
``~/hengbot-soak/_tmp/a550-fight-keep/2243-current.jsonl``.

Kept, as recorded: the boards of ``TURNS`` and the board before each, and the last spell list
before each.

    python tests/extract_n1a_550_serpent_storm_share_0102_fixture.py <fight.jsonl.gz>
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

TURNS = (38010441, 38010481, 38010507, 38010574, 38010777, 38010988, 38011505, 38011932, 38012442)


def main():
    source = Path(sys.argv[1])
    print(hashlib.sha256(source.read_bytes()).hexdigest(), source.name)
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        lines = list(stream)
    keep, before, spells = set(), None, None
    for index, line in enumerate(lines):
        row = json.loads(line)
        if row["type"] == "spell_list":
            spells = index
        elif row["type"] == "player_turn":
            if row["turn"] in TURNS:
                keep.update(at for at in (before, spells, index) if at is not None)
            before = index
    target = (Path(__file__).with_name("fixtures") / "n1a-550-serpent-storm-share-0102"
              / "state.jsonl.gz")
    target.parent.mkdir(exist_ok=True)
    with open(target, "wb") as raw, gzip.GzipFile("", "wb", 9, raw, mtime=0) as stream:
        for index in sorted(keep):
            stream.write(lines[index].encode("utf-8"))
    print(len(keep), target.stat().st_size)


if __name__ == "__main__":
    main()
