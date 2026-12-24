"""Extract tests/fixtures/n1d-020-poison-swamp-wait-1224/ (tests/test_n1d_020_poison_swamp_wait_1224_recorded.py).

Source: n1-d life-020 (Zombie Magic-Eater Lv37, max HP 639, build bot-ea5302717), dead on 鉄獄 64F on
2026-12-24 at 10:53:57, turn 2733283, on a deep poison swamp.  The automatic capture
~/hengbot-soak/n1-d/life-020/captures/20261224-105403-exit-no-marker, copied to ROOT (read-only;
``SOURCES``: name and sha256):

  state.jsonl.gz          the last 59 boards (2732213-2733283)
  bot-decisions.jsonl.gz  the last 187 decisions
  policy-state.json.gz    the policy state of turn 2732115: the absorbed-power lists
                          (``_me_device_lists``) and the floor's power uses (``_me_power_floor``)

Kept: every player-turn board of the capture with its live decision (sequence, turn, reason, key),
the lists and the power uses.

    python tests/extract_n1d_020_poison_swamp_wait_1224_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/n1d-020-poison-swamp-wait-death-1224/cap")
FIXTURE = Path(__file__).with_name("fixtures") / "n1d-020-poison-swamp-wait-1224"
SOURCES = {
    "state.jsonl.gz": "f170af0bc708157a4d042193dcadf7dd78106ca12334c696c4230d63a6ecd544",
    "bot-decisions.jsonl.gz": "c9f34ad4438f55bbd549987e8a9e0850d872f72c74c9dee832e9877751ac6dfe",
    "policy-state.json.gz": "4f5e5db5d99c60dc3ddd52efca8e06f3125bde31f075c67cb4a4cd134249709c",
}
DEPTH = 64


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    for name, digest in SOURCES.items():
        found = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        assert found == digest, (name, found)
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, decided = {}, {}
    for row in _rows("state.jsonl.gz"):
        if row.get("type") == "player_turn" and row["floor"]["level"] == DEPTH:
            boards.setdefault(row["turn"], []).append(row)
    for row in _rows("bot-decisions.jsonl.gz"):
        if row["turn"] in boards and row["floor"]["level"] == DEPTH:
            decided.setdefault(row["turn"], []).append(
                (row["decision_sequence"], row["turn"], row["reason"], row["key"]))
    rows, live = [], []
    for turn in sorted(boards):
        # A board shown again without a decision (a refused key's repeat) is left out.
        rows += boards[turn][-len(decided[turn]):]
        live += sorted(decided[turn])
    assert len(rows) == len(live), (len(rows), len(live))
    state = _rows("policy-state.json.gz")[0]["state"]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(live, ensure_ascii=False))
    _xz(FIXTURE / "me-powers.json.xz", json.dumps(
        {name: state[name] for name in ("_me_device_lists", "_me_power_floor")}, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
