"""Extract tests/fixtures/n1b-437-travel-interrupt-1208.json.xz (tests/test_n1b_437_travel_interrupt_1208_recorded.py).

Source: n1-b life-437 (Mindflayer Magic-Eater CL30, build bot-0ca4c1336), the incident capture of
the 2026-12-08 15:47:24 stop loop-detected (town-residence, turn 10476171)
(``jsonlog/incidents-n1b-437-154724``, read-only).  The capture has no town-arrival checkpoint;
kept:

- ``boards``: state.jsonl.gz rows by index: 0 the first board (turn 10475593, outside, the
  Ixitxachitl priest sensed by telepathy only), 17 the Home knowledge answer, 107 the stop board;
- ``pages``: the first page (page_top 0) each store other than the Home showed, by store type;
- ``decisions``: (sequence, turn, key, reason, y, x, route goal) of bot-decisions.jsonl.gz (the
  route goal is the ``route:store:<y>,<x>`` work id the town work receipt names, else None);
- ``residence``: bot-stdout.log's posted keys after the last ``<floor-transition:esc>`` (the
  driver's other ``<...>`` lines left out), up to the ``<loop-detected>`` line.

    python tests/extract_n1b_437_travel_interrupt_1208_fixture.py
"""
import gzip
import json
import lzma
import re
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-437-154724")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-437-travel-interrupt-1208.json.xz"
BOARDS = (0, 17, 107)
HOME = 7


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _goal(row):
    for receipt in row.get("town_work") or ():
        match = re.fullmatch(r"route:store:(\d+),(\d+)", (receipt.get("work") or {}).get("work_id") or "")
        if match:
            return [int(match.group(1)), int(match.group(2))]
    return None


def _residence():
    lines = (ROOT / "bot-stdout.log").read_text(encoding="utf-8").split("\n")
    start = max(index for index, line in enumerate(lines) if line == "<floor-transition:esc>")
    keys = []
    for line in lines[start + 1:]:
        if line.startswith("<loop-detected>"):
            return keys, line
        if line.startswith("<") and line.endswith(">") or line.startswith("<identify:"):
            continue
        keys.append(line)
    raise RuntimeError("no loop-detected line")


def main():
    states = _rows("state.jsonl.gz")
    pages = {}
    for row in states:
        store = row.get("store")
        if store and store["store_type"] != HOME and not store.get("page_top"):
            pages[str(store["store_type"])] = store
    keys, stop = _residence()
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "pages": pages,
        "decisions": [[row["decision_sequence"], row["turn"], row["key"], row["reason"],
                       row["position"]["y"], row["position"]["x"], _goal(row)]
                      for row in _rows("bot-decisions.jsonl.gz")],
        "residence": keys,
        "stop": stop,
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size, len(keys))


if __name__ == "__main__":
    main()
