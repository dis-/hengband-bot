"""Extract tests/fixtures/n1c-224-shard-gate-1128/ (tests/test_n1c_224_shard_gate_1128_recorded.py).

Source: n1-c life-224's town-arrival checkpoint of 2026-11-28 21:10:50 (zombie Magic-Eater CL47,
turn 9,002,081, Angband recall depth 95F, no shard resistance worn, ★革製スケイル・メイル『サルケットス』
{r酸破劣恐} at Home), copied read-only from the viewing server's
jsonlog/town-arrival/20261128-211050.865689511-turn9002081/ to
C:/hengband-backups/pdca/captures/n1c-224-loot-danger-1128/n1c-224-turn9002081/.  Live, the visit
went on to the tower (row 14, 'me-staff:travel-morivant') and recalled to 95F wearing
☆鋲付硬革よろい『魔力の虹結晶』 (+3 speed) without shard resistance.

The fixture keeps journal rows 0-15 with the checkpoint and the sidecars, xz-compressed
(tests/support/town_arrival_fixture.extract), the large loadout report left out.

    python tests/extract_n1c_224_shard_gate_1128_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

VISIT = Path("C:/hengband-backups/pdca/captures/n1c-224-loot-danger-1128/n1c-224-turn9002081")
TARGET = Path(__file__).with_name("fixtures") / "n1c-224-shard-gate-1128"
ROWS = 16


def main() -> None:
    extract(VISIT, TARGET, ROWS, frozenset({"_loadout_report_path"}))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
