"""Extract tests/fixtures/deep-explore-trip-1224/ (tests/test_deep_explore_trip_1224_recorded.py).

Source (copied read-only from the viewing server, 2026-12-24 23:43): n1-e life-026 (Magic-Eater,
Angband 90F), ``C:/hengband-backups/pdca/deep-explore-efficiency-1224/dec/cap/n1-e/``: the boards
``state.jsonl`` and the keys the live bot answered them with, ``dec.jsonl`` (decision log).

Kept: every board of one floor visit from its first turn to the board of a new explore goal
(``CASES``), each with the live key and reason of its turn and cell (``live``, None with none).

    python tests/extract_deep_explore_trip_1224_fixture.py
"""
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/deep-explore-efficiency-1224/dec/cap/n1-e")
CASES = {"west-item": (4701624, 4701905), "north-room": (4702189, 4702331)}
TARGET = Path(__file__).with_name("fixtures") / "deep-explore-trip-1224"
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path):
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def main():
    first, last = min(case[0] for case in CASES.values()), max(case[1] for case in CASES.values())
    live = {}
    for row in _rows(ROOT / "dec.jsonl"):
        if first <= row.get("turn", -1) <= last:
            cell = row["position"]
            live.setdefault((row["turn"], cell["y"], cell["x"]), [row["key"], row["reason"]])
    boards = [raw for raw in _rows(ROOT / "state.jsonl")
              if "grid_map" in raw and "player" in raw and first <= raw.get("turn", -1) <= last]
    TARGET.mkdir(parents=True, exist_ok=True)
    for case, (start, end) in CASES.items():
        rows = [{"live": live.get((raw["turn"], raw["player"]["y"], raw["player"]["x"])), "board": raw}
                for raw in boards if start <= raw["turn"] <= end]
        path = TARGET / f"{case}.json.xz"
        path.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False).encode("utf-8"),
                                       preset=PRESET))
        print(case, len(rows), sum(row["live"] is not None for row in rows), path.stat().st_size)


if __name__ == "__main__":
    main()
