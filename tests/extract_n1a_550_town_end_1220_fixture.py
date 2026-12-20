"""Extract tests/fixtures/n1a-550-town-end-1220/ (tests/test_n1a_550_town_end_1220_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv49, build bot-835bd5cad), the town-arrival
checkpoint of the return from Angband 90F at 2026-12-20 15:19:37 (decision 33937), a read-only copy
in C:/hengband-backups/pdca/n1a-550-town-end-1220/ of the life's ``jsonlog/town-arrival/``:

  town-arrival/20261220-151937.636187350-turn13034882/
                          rows 0-18 the visit's shopping and Home passes, row 19 the town end
                          adopted the open 1F set (``town:end-mining-adopt``), row 20 the stop
                          (no key, ``town:blocked:repetition``, the owner-halt of 15:20:03)

Kept: the checkpoint's 21 journal rows and every sidecar.

    python tests/extract_n1a_550_town_end_1220_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path("C:/hengband-backups/pdca/n1a-550-town-end-1220/jsonlog/town-arrival")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-end-1220"
ROWS = 21


def main():
    extract(ROOT / "20261220-151937.636187350-turn13034882", FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
