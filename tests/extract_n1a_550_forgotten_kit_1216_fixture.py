"""Extract tests/fixtures/n1a-550-forgotten-kit-1216/ (tests/test_n1a_550_forgotten_kit_1216_recorded.py).

Sources: the two stop captures of n1-a life-550 (Amberite Chaos Warrior Lv37, build
bot-045c261c7) in ``C:/hengband-backups/captures-n1a-550-1216/`` (copied read-only from the
viewing server), each ``state.jsonl.gz`` cut to its last town visit after 「記憶が薄れてしまった。」
(decision 52164):

* ``first`` -- ``20261216-112435-town-blocked-unmet-home-candidate-resolved`` lines 52-92
  (1-based): the arrival (turn 5332408) through the Home, the Temple and the Home again to the
  stop at turn 5333178 (decision 52230, town:blocked:unmet:home_candidate_resolved).  Line 62 is
  the Home list (``knowledge``).
* ``second`` -- ``20261216-122235-town-blocked-departure-unsatisfiable`` lines 43-87: the next
  visit after the restart, the arrival (turn 5476743) through the Home, the Alchemist, the Weapon
  Smith and the Home again to the stop at turn 5477271 (decision 19474,
  town:blocked:departure-unsatisfiable).  Line 58 is the Home list.

Kept: every response line of each slice, in order (``<case>.json.xz``).

    python tests/extract_n1a_550_forgotten_kit_1216_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/captures-n1a-550-1216")
CASES = {
    "first": ("20261216-112435-town-blocked-unmet-home-candidate-resolved", 52, 92),
    "second": ("20261216-122235-town-blocked-departure-unsatisfiable", 43, 87),
}
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-forgotten-kit-1216"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for case, (capture, first, last) in CASES.items():
        source = ROOT / capture / "state.jsonl.gz"
        lines = [line for line in gzip.decompress(source.read_bytes()).decode("utf-8").splitlines()
                 if line.strip()]
        rows = [json.loads(line) for line in lines[first - 1:last]]
        path = TARGET / f"{case}.json.xz"
        path.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False).encode("utf-8"),
                                       preset=PRESET))
        print(case, len(rows), path.stat().st_size)


if __name__ == "__main__":
    main()
