"""Extract tests/fixtures/adjacent-bow-1225.json.xz (tests/test_adjacent_bow_beats_melee_1225_recorded.py).

Sources (read-only copies under C:/hengband-backups/pdca):

* ``stop``: the last board of n1-b life-472's capture 20261225-095921-stall-melee;
* ``melee``: one board each of n1-a life-525 (Warrior Lv40, 49F) and life-546 (Rogue Lv46, 58F),
  with rounds for the launcher in the pack, whose blow was the stronger answer (MELEE: file, turn).

Prints the sha256 of each source file read.

    python tests/extract_adjacent_bow_1225_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband-backups/pdca")
STOP = "n1b-472-melee-stall-dualwield-1225/20261225-095921-stall-melee/state.jsonl.gz"
MELEE = (("captures/n1a-525-death-1115/20261115-210602-exit-no-marker/state.jsonl.gz", 12041124),
         ("captures/n1a-546-ranged-kill-loop-1130/capture/state.jsonl.gz", 9565786))
FIXTURE = Path(__file__).with_name("fixtures") / "adjacent-bow-1225.json.xz"


def boards(name):
    data = (SOURCE / name).read_bytes()
    print(hashlib.sha256(data).hexdigest(), name)
    return [json.loads(line) for line in gzip.decompress(data).splitlines()]


def main():
    kept = {"stop": boards(STOP)[-1],
            "melee": [next(board for board in boards(name) if board["turn"] == turn)
                      for name, turn in MELEE]}
    FIXTURE.write_bytes(lzma.compress(json.dumps(kept, ensure_ascii=False).encode("utf-8"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
