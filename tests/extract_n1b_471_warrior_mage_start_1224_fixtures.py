"""Extract tests/fixtures/n1b-<life>-warrior-mage-start-1224/ (test_n1b_471_warrior_mage_start_1224_recorded).

Source: the opening town visit (town-arrival checkpoint of turn 1) of n1-b lives 468 and 471, Lv1
Amberite Warrior-Mages, whose Q34-first opening released them on the DPS floor (server
~/hengbot-soak/n1-b/life-<n>/jsonlog/town-arrival; the sha256 of each source file is in the test).

    PYTHONPATH="src;tests;." python tests/extract_n1b_471_warrior_mage_start_1224_fixtures.py <dir with n1b468, n1b471>

Only this tool reads the lives; the committed test reads the fixtures alone.
"""
import tests  # noqa: F401 -- isolate runtime files before policy imports

import sys
from pathlib import Path

from support.town_arrival_fixture import extract

FIXTURES = Path(__file__).with_name("fixtures")
VISITS = {
    "468": "20261223-175747.041981915-turn1",
    "471": "20261224-010808.763294544-turn1",
}


def main() -> None:
    root = Path(sys.argv[1])
    for life, visit in VISITS.items():
        source = next((root / f"n1b{life}").rglob(visit))
        extract(source, FIXTURES / f"n1b-{life}-warrior-mage-start-1224", 40)


if __name__ == "__main__":
    main()
