"""Extract tests/fixtures/n1c-253-death-74f-1228/ (tests/test_n1c_253_death_74f_1228_recorded.py).

Source: n1-c life-253 (Zombie Magic-Eater Lv40, max HP 746, build bot-698fcf293), dead on 鉄獄 74F on
2026-12-28 at 18:43:20.  The automatic capture 20261228-184324-exit-no-marker, copied to ROOT
(read-only; ``SOURCES``: name and sha256):

  state.jsonl.gz          the last boards
  bot-decisions.jsonl.gz  the last 221 decisions
  policy-state.json.gz    the policy state of the arrival: the absorbed-power lists
                          (``_me_device_lists``) and the floor's power uses (``_me_power_floor``)

Kept: every player-turn board of the capture on the floor with its live decision (sequence, turn,
reason, key), the power lists the boards after it answered, the lists and the power uses.

    python tests/extract_n1c_253_death_74f_1228_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/n1c-253-death-74f/20261228-184324-exit-no-marker")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-253-death-74f-1228"
SOURCES = {
    "state.jsonl.gz": "63e8173f7ed0619aa5685ea97c2f772aa47d0bb58ab3af8c4a1873c4efa699bd",
    "bot-decisions.jsonl.gz": "d5d43c8c589bf8d64432dc21722646a2d36c96ef77f989ca632b39950a967e0b",
    "policy-state.json.gz": "f4c32c53a4d406fba2a4a7df1d52f3461bbe12b89e6cbb7d11a06c8e6f9acb3b",
}
DEPTH = 74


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
        # The board after the death has no decision; one shown again without a decision is left out.
        if turn in decided:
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
