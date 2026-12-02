"""Extract tests/fixtures/n1c-228-leave-walk-flip-1202/ (tests/test_deep_leave_walk_flip_1202_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv50, HP 1028, Angband 83F), live on build
bot-06975e862, stopped by the viewing server's loop detector at 2026-12-02 17:24:13 (turn
31656360): the deep_t1_verdict LEAVE's stuck walk ``stuck:deep-walk`` stepped '9' from (15,96)
and '1' from (14,97), 32 decisions, with full HP and no hostile in view.  Read-only copies in
C:/hengband-backups/pdca/captures/deep-forced-recall-1202/ (cut on the viewing server from
~/hengbot-soak/n1-c/life-228/incident-captures/20261202-172412-loop-detected/):

  dfr-83f-boards.jsonl.gz  the player_turn boards of the snapshot ring's live tail (its gzip
                           members from the first whole one: turns 31650915 - 31656360, 83F)
  dfr-83f-rows.jsonl.gz    the bot-decisions rows of the same stretch (time, sequence, turn,
                           floor, position, HP, reason, key, verdict, rung)
  dfr-me-lists.json        the absorbed-power lists of the capture's town-arrival checkpoint
                           (turn 31621372), read on the server with the bot's own venv

Kept: the boards from the last LEAVE stretch's start (FIRST) to the stop, one per decided turn,
their live (turn, reason, key) and the lists.

    python tests/extract_n1c_228_leave_walk_flip_1202_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-forced-recall-1202")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-leave-walk-flip-1202"
FIRST, LAST = 31655988, 31656360


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with gzip.open(ROOT / "dfr-83f-rows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["f"] == [1, 83, 0] and row["r"] != "loop-detected":
                decided[row["turn"]] = (row["turn"], row["r"], row["k"])
    boards, seen = [], set()
    with gzip.open(ROOT / "dfr-83f-boards.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["turn"] in decided and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-83f.jsonl.xz", "\n".join(boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    lists = json.loads((ROOT / "dfr-me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
