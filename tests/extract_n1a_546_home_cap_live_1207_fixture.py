"""Extract tests/fixtures/n1a-546-home-cap-live-1207/ (tests/test_n1a_546_home_cap_live_1207_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-19d4e51c3, the home-supply-cap deploy), the
evidence of 2026-12-07 23:15 (``jsonlog/incidents-n1a-546-home-cap-live-1207``, read-only): the last
400 game boards (n1a-state.jsonl) and the last 900 decision records (n1a-dec.jsonl).  Kept
(``boards.json.xz``):

* ``dungeon``: state row 363, the last dungeon board before the town visit (recalling, turn
  15398369);
* ``arrival``: state row 364, the first town board of the visit (turn 15398372, decision 879);
* ``home_page``: state row 368, the Home page the visit showed (240 of 240 rows, page 0, turn
  15398418, decision 880);
* ``decisions``: decision rows 879-900 of the visit, (turn, key, reason) each.

    python tests/extract_n1a_546_home_cap_live_1207_fixture.py
"""
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband/bot-client/jsonlog/incidents-n1a-546-home-cap-live-1207")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-cap-live-1207"
ROWS = {"dungeon": 363, "arrival": 364, "home_page": 368}
DECISIONS = range(879, 901)
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    with (SOURCE / "n1a-state.jsonl").open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    kept = {name: rows[number - 1] for name, number in ROWS.items()}
    decisions = []
    with (SOURCE / "n1a-dec.jsonl").open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, start=1):
            if number in DECISIONS:
                row = json.loads(line)
                decisions.append([row["turn"], row["key"], row["reason"]])
    kept["decisions"] = decisions
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(kept, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
