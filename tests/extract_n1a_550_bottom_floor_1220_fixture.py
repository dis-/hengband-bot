"""Extract tests/fixtures/n1a-550-bottom-floor-1220/ (tests/test_n1a_550_bottom_floor_1220_recorded.py).

Sources (copied read-only from the viewing server to C:/hengband-backups/pdca/n1a-550-progress-1220/):
n1-a life-550 (Amberite Chaos Warrior Lv48, build bot-0d4e53528).

* ``capture-104921/`` -- the server's stop capture 20261220-104921-stall-floor-dwell-search (Orc
  cave 23F, the dungeon's last floor, 2026-12-20 10:49:21): its ``state.jsonl.gz`` (the 51
  player-turn boards before the stop), ``bot-decisions.jsonl.gz`` (their decisions),
  ``policy-state.json.gz`` (the 10:48:46 policy summary: the remembered terrain, the visit counts,
  the probed frontiers) and ``exploration-ledger.json.gz`` (the floor's ledger).
* ``tl-1952.jsonl.gz`` -- the boards of jsonlog/snapshots/snapshots-20261220-100310-ef4576.jsonl.gz
  from turn 12626150 to 12626219: the Dark cave 71F walk before the bot's own Teleport Level
  (summoner:teleport-level, arrivals.jsonl ``"lr"``) at turn 12626215 and the 72F arrival.

    python tests/extract_n1a_550_bottom_floor_1220_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/n1a-550-progress-1220")
CAPTURE = ROOT / "capture-104921"
TELEPORT_BOARDS = ROOT / "tl-1952.jsonl.gz"
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-bottom-floor-1220"
PRESET = 9 | lzma.PRESET_EXTREME
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")
# The Dark cave 71F boards kept: the walk's last ones before the read (turn 12626215) and it.
TELEPORT_TURNS = (12626207, 12626210, 12626213, 12626215)


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _write(name, value):
    path = TARGET / name
    path.write_bytes(lzma.compress(json.dumps(value, ensure_ascii=False).encode("utf-8"),
                                   preset=PRESET))
    print(name, path.stat().st_size)


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    boards = [row for row in _lines(CAPTURE / "state.jsonl.gz") if row.get("type") == "player_turn"]
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
                  "reason": row["reason"], "position": row.get("position"),
                  "down_stairs": row["map_memory"]["down_stairs"],
                  "up_stairs": row["map_memory"]["up_stairs"],
                  "choose_key_ms": (row.get("timing") or {}).get("choose_key_ms")}
                 for row in _lines(CAPTURE / "bot-decisions.jsonl.gz")]
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        summary = json.load(stream)
    with gzip.open(CAPTURE / "exploration-ledger.json.gz", "rt", encoding="utf-8") as stream:
        ledger = json.load(stream)
    _write("bottom.json.xz", {
        "source": CAPTURE.name, "summary_created_at": summary["created_at"],
        "boards": boards, "decisions": decisions,
        "terrain": {name: summary["terrain"][name] for name in TERRAIN},
        "visit_counts": [[*row["key"], row["count"]] for row in summary["state"]["_visit_counts"]],
        "probed_frontiers": summary["state"]["_probed_frontiers"],
        "ledger": ledger,
    })
    teleport = []
    for row in _lines(TELEPORT_BOARDS):
        if row["turn"] in TELEPORT_TURNS and row["floor"]["level"] == 71:
            teleport.append(row)
    _write("teleport-level.json.xz", teleport)


if __name__ == "__main__":
    main()
