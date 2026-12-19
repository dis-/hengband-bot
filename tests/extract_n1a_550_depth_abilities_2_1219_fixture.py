"""Extract tests/fixtures/n1a-550-depth-abilities-2-1219/ (tests/test_n1a_550_depth_abilities_2_1219_recorded.py).

Source (a stop capture copied read-only from the viewing server): n1-a life-550 (Amberite Chaos
Warrior Lv46, 1,800 gold, build bot-c7136d9ee), ``C:/hengband-backups/state-logs/
n1a-550-depth-abilities-20261219/n1a550c.tgz``: from its ``state.jsonl.gz`` the town boards (no
store page) the visit's last decisions were made on -- the identify-staff stock-out exit
(2026-12-19 22:10:07, turn 11549241, decision 32903), the town end's adoption (22:10:40, turn
11549483, decision 32913) and the stop (22:10:42, turn 11549485, decision 32914,
``town:blocked:survival:depth_abilities``) -- and from its ``bot-decisions.jsonl.gz`` those three
decisions' key, reason and target (``decisions.json.xz``).

    python tests/extract_n1a_550_depth_abilities_2_1219_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1a-550-depth-abilities-20261219/n1a550c.tgz")
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-depth-abilities-2-1219"
PRESET = 9 | lzma.PRESET_EXTREME
TURNS = {"stockout.json.xz": 11549241, "adopt.json.xz": 11549483, "stop.json.xz": 11549485}
SEQUENCES = (32903, 32913, 32914)


def _lines(archive, suffix):
    member = next(name for name in archive.getnames() if name.endswith(suffix))
    data = archive.extractfile(member).read()
    return [json.loads(line) for line in
            gzip.GzipFile(fileobj=io.BytesIO(data)).read().decode("utf-8").splitlines() if line.strip()]


def _write(name, value):
    path = TARGET / name
    path.write_bytes(lzma.compress(json.dumps(value, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(name, path.stat().st_size)


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    with tarfile.open(CAPTURE) as archive:
        rows = _lines(archive, "/state.jsonl.gz")
        decisions = _lines(archive, "/bot-decisions.jsonl.gz")
    for name, turn in TURNS.items():
        # The last town board of that turn outside a store page (the board the decision was made on).
        row = [row for row in rows if row.get("turn") == turn and not row.get("store")
               and (row.get("floor") or {}).get("dungeon_id") == 0][-1]
        _write(name, row)
    _write("decisions.json.xz", [
        {"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
         "reason": row["reason"], "target_dungeon_id": row["over_extension"]["target_dungeon_id"],
         "gold": row["player"]["gold"], "free": row["inventory"]["free"]}
        for row in decisions if row["decision_sequence"] in SEQUENCES])


if __name__ == "__main__":
    main()
