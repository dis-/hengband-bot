"""Extract tests/fixtures/n1c-248-cover-step-haste-1223/ (tests/test_n1c_248_cover_step_haste_1223_recorded.py).

Source: n1-c life-248 (Magic-Eater, max HP 789), killed on 鉄獄 66F on 2026-12-23 at 20:14:35, beside an
angel pit.  Read-only cuts of ~/hengbot-soak/n1-c/life-248/ into the worktree's
jsonlog/incidents-n1c-248/ (``SOURCES``: name and sha256):

  state-visit.jsonl.gz     state.jsonl from its line 1413 (the last town arrival) to the death
  decisions-tail.jsonl.gz  the last 3000 lines of jsonlog/bot-decisions.jsonl
  policy-state.json.gz     captures/20261223-201435-exit-no-marker/policy-state.json.gz: the
                           absorbed-power lists (``_me_device_lists``)

Kept: every player-turn board of 66F from FIRST to the death with its live decision (sequence,
turn, reason, key), and the lists.

    python tests/extract_n1c_248_cover_step_haste_1223_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1c-248"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-248-cover-step-haste-1223"
SOURCES = {
    "state-visit.jsonl.gz": "e8beb4360cbb1b96170477f3bed97ea62b66faa519aa138965cb49c864ef4b55",
    "decisions-tail.jsonl.gz": "3c6e7ca547ec868684f995e3e1c0a4711865197b38f0f4c2f249d56576d14280",
    "policy-state.json.gz": "911cda351984b29142914b97a6cadcba2c3fd3940f91bd46aefd6ecbed681d67",
}
DEPTH = 66
FIRST = 4357482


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
    for row in _rows("state-visit.jsonl.gz"):
        if row.get("type") == "player_turn" and row["floor"]["level"] == DEPTH and row["turn"] >= FIRST:
            boards.setdefault(row["turn"], []).append(row)
    for row in _rows("decisions-tail.jsonl.gz"):
        if row["turn"] in boards and row["floor"]["level"] == DEPTH:
            decided.setdefault(row["turn"], []).append(
                (row["decision_sequence"], row["turn"], row["reason"], row["key"]))
    rows, live = [], []
    for turn in sorted(boards):
        # A board shown again without a decision (a refused key's repeat) is left out.
        rows += boards[turn][-len(decided[turn]):]
        live += sorted(decided[turn])
    assert len(rows) == len(live), (len(rows), len(live))
    lists = _rows("policy-state.json.gz")[0]["state"]["_me_device_lists"]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(live, ensure_ascii=False))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
