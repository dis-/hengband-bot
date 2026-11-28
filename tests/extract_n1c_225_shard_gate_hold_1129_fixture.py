"""Extract tests/fixtures/n1c-225-shard-gate-hold-1129/ (tests/test_n1c_225_shard_gate_hold_1129_recorded.py).

Source: n1-c life-225's town-arrival checkpoint of 2026-11-29 07:59:37 (zombie Magic-Eater CL41,
turn 4,892,594, Angband recall depth 69F, permanent speed +3), copied read-only from the viewing
server's jsonlog/town-arrival/20261129-075937.714654123-turn4892594/ to
C:/hengband-backups/pdca/captures/shard-gate-hold-1129/n1c-225-turn4892594/.  The fixture keeps
journal rows 0-5 with the checkpoint and the sidecars (tests/support/town_arrival_fixture.extract),
the large loadout report left out.

    python tests/extract_n1c_225_shard_gate_hold_1129_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/captures/shard-gate-hold-1129/n1c-225-turn4892594")
TARGET = Path(__file__).with_name("fixtures") / "n1c-225-shard-gate-hold-1129"
ROWS = 6


def main() -> None:
    extract(VISIT, TARGET, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
