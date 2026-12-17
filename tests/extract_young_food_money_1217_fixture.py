"""Extract tests/fixtures/young-food-money-1217/ (tests/test_young_food_money_1217_recorded.py).

Sources (stop captures copied read-only from the viewing server):

* ``n1e`` -- n1-e life-016 (Zombie Magic-Eater Lv8, build bot-92234b835),
  ``C:/hengband-backups/state-logs/n1e-016-food-ready-20261217/
  20261217-122644-town-blocked-survival-food-ready/state.jsonl.gz``, every line (104): the town
  visit where a thief stole the staple, the food purchases, the two Yeek Cave 1F runs that absorbed
  them, and the return with 20 gold to the stop (turn 413772).
* ``n1a`` -- n1-a life-550 (Amberite Chaos Warrior Lv44), ``C:/hengband-backups/state-logs/
  n1a-550-food-ready-20261217/20261217-123501-town-blocked-survival-food-ready/state.jsonl.gz``,
  its last line only: the board of town:blocked:survival:food_ready (turn 7762563).

Kept: the response lines named, in order (``<case>.json.xz``).

    python tests/extract_young_food_money_1217_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/state-logs")
CASES = {
    "n1e": ("n1e-016-food-ready-20261217/20261217-122644-town-blocked-survival-food-ready",
            1, None),
    "n1a": ("n1a-550-food-ready-20261217/20261217-123501-town-blocked-survival-food-ready",
            -1, None),
}
TARGET = Path(__file__).with_name("fixtures") / "young-food-money-1217"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for case, (capture, first, last) in CASES.items():
        source = ROOT / capture / "state.jsonl.gz"
        lines = [line for line in gzip.decompress(source.read_bytes()).decode("utf-8").splitlines()
                 if line.strip()]
        start = first - 1 if first > 0 else len(lines) + first
        rows = [json.loads(line) for line in lines[start:last]]
        path = TARGET / f"{case}.json.xz"
        path.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False).encode("utf-8"),
                                       preset=PRESET))
        print(case, len(rows), path.stat().st_size)


if __name__ == "__main__":
    main()
