"""Extract tests/fixtures/n1c-235-finale-check-stall-1211/ for
test_n1c_235_finale_check_stall_1211_recorded.

Source: n1-c life-235's incident capture
``incident-captures/20261211-230605-town-blocked-repetition/town-arrival/``
(Zombie Magic-Eater Lv50, 2026-12-11 23:04:59, turn 5637481: the town arrival after the
expedition's recall from 99F, every journal row through the stop's own, 168 rows).

    python tests/extract_n1c_235_finale_check_stall_1211_fixture.py <capture>/town-arrival
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import extract  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-235-finale-check-stall-1211"
ROWS = 168


def main() -> None:
    extract(Path(sys.argv[1]), FIXTURE, ROWS)


if __name__ == "__main__":
    main()
