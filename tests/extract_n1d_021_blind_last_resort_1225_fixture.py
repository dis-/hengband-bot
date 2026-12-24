"""Extract tests/fixtures/n1d-021-blind-last-resort-1225/ (tests/test_n1d_021_blind_last_resort_1225_recorded.py).

Source: n1-d life-021 (Zombie Magic-Eater Lv26, max HP 402), dead on 鉄獄 29F on 2026-12-24 at 11:36:54
after turn 1781678.  The automatic capture
~/hengbot-soak/n1-d/life-021/captures/20261224-113659-exit-no-marker, copied to ROOT (read-only;
``SOURCES``: name and sha256).

Kept: every player-turn board of the 29F visit with its live decision (sequence, turn, reason,
key), and from the policy state (turn 1781571) the absorbed-power lists (``_me_device_lists``).

    python tests/extract_n1d_021_blind_last_resort_1225_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/n1d-021-blind-death-29f-1224/cap")
FIXTURE = Path(__file__).with_name("fixtures") / "n1d-021-blind-last-resort-1225"
SOURCES = {
    "state.jsonl.gz": "2925b5c169ad24c5770581e2f1ed19d8cfdc80344f54159ed805dcf1cf3e149a",
    "bot-decisions.jsonl.gz": "592a134112c69584982e51e95d6e1c35433bfd9f5abf6a131570ce3cb2f2bfb6",
    "policy-state.json.gz": "2777f508a19d57398ed90a45e063970865e55175ac9823e430bbe10e0e970c80",
}
DEPTH = 29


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
        {name: state[name] for name in ("_me_device_lists",)}, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
