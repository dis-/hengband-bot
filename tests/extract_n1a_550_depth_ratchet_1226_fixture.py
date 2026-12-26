"""Extract the fixtures of test_n1a_550_depth_ratchet_1226_recorded.py.

Source: n1-a life-550 (Amberite Chaos-Warrior Lv50), 2026-12-26; read-only copies in
C:/hengband-backups/pdca/n1a-recall-depth-ratchet-1226/.

- ``n1a-550-depth-ratchet-1226``: the town arrival ``20261226-191841.523637371-turn24489203``
  (build bot-3636ce866), all 64 rows up to the Word of Recall, and ``boards.jsonl.xz``: four raw
  boards of ``snapshots-current.jsonl.gz`` -- turns 24488893 (56F, the recall read with 59F saved),
  24488895 (the board after it, 56F saved), 24496481 (the next landing on 56F) and 24501708 (54F,
  the recall read with 56F saved).
- ``n1a-550-pack-full-dive-1226``: the town arrival of 14:00:07, turn 24299831 (build
  bot-2b5dd9bf0; the capture ``20261226-140047-town-blocked-supply-load-retained-food_ready``), its
  first row: the end of a dive that filled the pack with 1 item kept and 15 emergencies.

    python tests/extract_n1a_550_depth_ratchet_1226_fixture.py <copies>
"""
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

ARRIVAL = "jsonlog/town-arrival/20261226-191841.523637371-turn24489203"
PACK_FULL = ("incident-captures/20261226-140047-town-blocked-supply-load-retained-food_ready/"
             "town-arrival")


def main() -> None:
    copies, fixtures = Path(sys.argv[1]), Path(__file__).with_name("fixtures")
    ratchet = fixtures / "n1a-550-depth-ratchet-1226"
    extract(copies / ARRIVAL, ratchet, 64)
    (ratchet / "boards.jsonl.xz").write_bytes(
        lzma.compress((copies / "boards.jsonl").read_bytes(), preset=PRESET))
    full = fixtures / "n1a-550-pack-full-dive-1226"
    extract(copies / PACK_FULL, full, 1)
    for fixture in (ratchet, full):
        print(fixture.name, sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
