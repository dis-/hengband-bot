"""Extract tests/fixtures/n1e-022-teleport-level-sink-1221/ (tests/test_n1e_022_teleport_level_sink_1221_recorded.py).

Sources: the server's stop captures of n1-e life-022 (Magic-Eater Lv40, max HP 776, build
bot-084f09767), kept in C:/hengband-backups/state-logs/n1e-022-81f-no-destruction-20261221/:

* ``n1e022b.tgz`` -- captures/20261221-021653-dungeon-blocked-deep-arrival-without-destruction
  (A: Angband 79F -> 81F, ``sensed-t1:phase`` 'rg');
* ``n1e022c.tgz`` -- captures/20261221-022058-dungeon-blocked-deep-arrival-without-destruction
  (B: the Castle 63F -> 65F, ``no-wait:escape-scroll`` 'rg').

Each archive extracted into its own empty directory; pass the two capture directories:

    python tests/extract_n1e_022_teleport_level_sink_1221_fixture.py <capture A> <capture B>

Kept: the last ``KEPT`` player-turn boards of the floor the Teleport Level was read on (the read
board last) and the decisions of those turns, and the arrival board after it.
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

TARGET = Path(__file__).with_name("fixtures") / "n1e-022-teleport-level-sink-1221"
PRESET = 9 | lzma.PRESET_EXTREME
KEPT = 12


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _extract(capture: Path, name: str):
    decisions = _lines(capture / "bot-decisions.jsonl.gz")
    read = next(row for row in reversed(decisions) if row["key"] == "rg")
    boards = [row for row in _lines(capture / "state.jsonl.gz") if row.get("type") == "player_turn"]
    index = max(i for i, row in enumerate(boards) if row["turn"] == read["turn"])
    level = boards[index]["floor"]["level"]
    start = index
    while start > 0 and index - start + 1 < KEPT and boards[start - 1]["floor"]["level"] == level:
        start -= 1
    kept = boards[start:index + 1]
    turns = {row["turn"] for row in kept}
    value = {
        "source": capture.name,
        "boards": kept,
        "arrival": boards[index + 1],
        "decisions": [{"turn": row["turn"], "key": row["key"], "reason": row["reason"]}
                      for row in decisions if row["turn"] in turns],
    }
    path = TARGET / name
    path.write_bytes(lzma.compress(json.dumps(value, ensure_ascii=False).encode("utf-8"),
                                   preset=PRESET))
    print(name, len(kept), path.stat().st_size)


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    _extract(Path(sys.argv[1]), "a-angband-79.json.xz")
    _extract(Path(sys.argv[2]), "b-castle-63.json.xz")


if __name__ == "__main__":
    main()
