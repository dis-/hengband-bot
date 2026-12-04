"""Extract tests/fixtures/n1c-231-zone-exit-1205/ (tests/test_deep_zone_exit_1205_recorded.py).

Source: n1-c life-231 (zombie Magic-Eater Lv46, HP 839-940, Angband 87-90F), live on builds
bot-9ca3dec0d / bot-13fcd21a2 (the same 50F+ code as bot-310fb1e20), 2026-12-04 22:55 -
2026-12-05 01:32.  Read-only copies in C:/hengband-backups/pdca/captures/deep-forced-recall-1205/
(cut on the viewing server from ~/hengbot-soak/n1-c/life-231/jsonlog/):

  rows-n1-c_life-231.jsonl.gz    the bot-decisions rows (time, turn, floor, position, HP, reason,
                                 key, verdict, rung, overextend ceiling ``oe``)
  boards-n1-c_life-231.jsonl.gz  the player_turn boards of the snapshot ring for each forced
                                 recall's window (up to 120 decisions before the read)
  windows.json                   the windows: [first turn, last turn, read turn, reason, time]
  n1c-231-me-lists.json          the absorbed-power lists of the town-arrival checkpoint of
                                 01:13 (incident-captures/*/town-arrival/policy.pkl, read on Windows)

Kept, for each case (``CASES``: the ``stuck:deep-recall`` reads standing on a cell whose T1 danger
reaches the HP, every neighbour in that zone, replayed at 0.97 - 0.99 of live's keys): the boards
from the window's start to the read, one per decided turn, their live (turn, reason, key) and the
row's overextend ceiling; the lists once.

    python tests/extract_n1c_231_zone_exit_1205_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-forced-recall-1205")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-zone-exit-1205"
# name: (the window's first turn, the read's turn)
CASES = {
    "90f-0050": (3921401, 3921733),
    "88f-0100": (3944911, 3945183),
}


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    rows = []
    with gzip.open(ROOT / "rows-n1-c_life-231.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            rows.append(json.loads(line))
    by_turn = {}
    with gzip.open(ROOT / "boards-n1-c_life-231.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            board = json.loads(line)
            if board.get("type") == "player_turn" and board["turn"] not in by_turn:
                by_turn[board["turn"]] = board
    live = {}
    for name, (first, read) in CASES.items():
        decided = {}
        for row in rows:
            turn = row.get("turn")
            if turn is not None and first <= turn <= read and turn not in decided and turn in by_turn:
                decided[turn] = row
        turns = sorted(decided)
        boards = [json.dumps(by_turn[turn], ensure_ascii=False) for turn in turns]
        _xz(FIXTURE / f"boards-{name}.jsonl.xz", "\n".join(boards) + "\n")
        live[name] = {"ceiling": decided[turns[0]].get("oe"),
                      "decisions": [(turn, decided[turn]["r"], decided[turn]["k"]) for turn in turns]}
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(live, ensure_ascii=False))
    lists = json.loads((ROOT / "n1c-231-me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print({name: len(case["decisions"]) for name, case in live.items()},
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
