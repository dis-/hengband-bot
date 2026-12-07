"""Extract tests/fixtures/n1c-232-eqtxn-repeat-1206/ (tests/test_n1c_232_eqtxn_repeat_1206_recorded.py).

Source: n1-c life-232 (Zombie Magic-Eater Lv39, build bot-3daf181b7), stopped at the Outpost Home
2026-12-06 14:34:08 with town:blocked:stage-deadline:equipment (turn 2989466), the incident
capture ``jsonlog/incidents-n1c-232-143408/20261206-143408-town-blocked-stage-deadline-equipment``
(read-only).  The capture holds no town-arrival checkpoint, so no visit can be replayed; kept are
the two last boards of the loop's fifth round, as the game sent them:

* ``board.json.xz``: the last ``player_turn`` state line (turn 2989466, at the Home's entrance,
  the 耐混乱の指輪 worn in sub_ring, its copy on the Home's shelf);
* ``home.json.xz``: the last ``~9`` Home list (``knowledge``, category home, the same turn).

    python tests/extract_n1c_232_eqtxn_repeat_1206_fixture.py <capture>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-232-eqtxn-repeat-1206"
STOP_TURN = 2989466


def main() -> None:
    with gzip.open(Path(sys.argv[1]) / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    board = [row for row in rows if row["type"] == "player_turn" and row["turn"] == STOP_TURN][-1]
    home = [row for row in rows if row["type"] == "knowledge" and row["turn"] == STOP_TURN][-1]
    FIXTURE.mkdir(parents=True, exist_ok=True)
    for name, row in (("board.json.xz", board), ("home.json.xz", home)):
        (FIXTURE / name).write_bytes(lzma.compress(
            json.dumps(row, ensure_ascii=False).encode("utf-8"), preset=9 | lzma.PRESET_EXTREME))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
