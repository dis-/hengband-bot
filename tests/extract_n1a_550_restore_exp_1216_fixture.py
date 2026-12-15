"""Extract tests/fixtures/n1a-550-restore-exp-1216/ (tests/test_n1a_550_restore_exp_1216_recorded.py).

Sources: the viewing server's board snapshots of n1-a life-550 (Amberite Chaos Warrior) on
2026-12-16, ``~/hengbot-soak/n1-a/life-550/jsonlog/snapshots/``, cut read-only with ``sed -n``
and copied to the implementer's scratchpad:

* ``visit`` -- ``snapshots-20261216-025415-10a24d.jsonl.gz`` lines 563-610: a town visit with
  exp 382,875 / max 624,832 (Lv32, max Lv33), from the arrival through the Home, General store,
  Magic shop, Alchemist and Temple (line 598, Restore Life Levels on the shelf at 510 gold, the
  player at 19,149 gold) to the walk away from the Temple.
* ``slight`` -- ``snapshots-20261216-014520-53684d.jsonl.gz`` lines 1419-1426 and 1600-1610: a
  town visit with exp 600,717 / max 613,077 (2.0% below, Lv33 = max Lv33); line 1606 of the
  source (index 14 here) is the Temple page with Restore Life Levels at 519 gold.

Kept: every response line of the slice, in order (``<case>.json.xz``).

    python tests/extract_n1a_550_restore_exp_1216_fixture.py <case> <slice.gz> [<case> <slice.gz>]
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

TARGET = Path(__file__).with_name("fixtures") / "n1a-550-restore-exp-1216"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for index in range(1, len(sys.argv) - 1, 2):
        case, source = sys.argv[index], Path(sys.argv[index + 1])
        rows = [json.loads(line) for line in gzip.decompress(source.read_bytes()).decode("utf-8")
                .splitlines() if line.strip()]
        path = TARGET / f"{case}.json.xz"
        path.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False).encode("utf-8"),
                                       preset=PRESET))
        print(case, len(rows), path.stat().st_size)


if __name__ == "__main__":
    main()
