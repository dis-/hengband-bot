"""Extract the n1-b life-444 ESP-threat rest fixtures (Mind Flayer Magic-Eater, 2026-12-10).

Sources (~/hengbot-soak/n1-b/life-444/jsonlog/, read-only):

- snapshots/*.jsonl.gz: the player-turn boards before each in-dungeon Word of Recall read (the
  board before ``recalling`` turns true), cut to the last 10 boards a read into
  ``onsets444w.jsonl.gz`` (``{"kind": "onset", "turn": ..., "window": [...]}``).
- town-arrival/20261210-143658.197493255-turn6212681/policy.pkl: the absorbed power lists
  (``_me_device_lists``) of the 14:36:58 town arrival, as ``me-lists-6212681.json``.

Kept windows (the last board of each is the read's decision board):

- QUIET (Angband 35F, turn 6145933, 14:16:24, HP 223/353): recorded esp-threat:leave-recall
  (bot-decisions.jsonl); two awake アポトキシン・コボルド (level 24, killed before) 14-15 off.
- LEAVE (Angband 30F, turn 5394714, Lv33, HP 190/339): a Recall read (the decision rows of that
  hour are rotated away; the replay reads esp-threat:leave-recall); an awake サイクロプス, a race
  never killed (no printed level), 17 off made the tier strong.

    python tests/extract_n1b_444_esp_quiet_rest_1210_fixtures.py <onsets444w.jsonl.gz> <me-lists.json>
"""
import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).with_name("fixtures")
QUIET_TURN = 6145933
LEAVE_TURN = 5394714
BOARDS = 10
WINDOWS = (
    (QUIET_TURN, "n1b-444-esp-quiet-rest-1210.jsonl.gz"),
    (LEAVE_TURN, "n1b-444-esp-unknown-leave-1210.jsonl.gz"),
)


def main() -> None:
    source, lists = Path(sys.argv[1]), Path(sys.argv[2])
    wanted = dict(WINDOWS)
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            if record["kind"] != "onset":
                continue
            window = record["window"][-BOARDS:]
            target = wanted.get(window[-1]["turn"])
            if target is None:
                continue
            path = FIXTURES / target
            with gzip.GzipFile(path, "wb", mtime=0) as out:
                for board in window:
                    out.write((json.dumps(board, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
            print(path, path.stat().st_size, len(window))
    target = FIXTURES / "n1b-444-me-lists-6212681-1210.json"
    rows = json.loads(lists.read_text(encoding="utf-8"))
    target.write_text(json.dumps({"lists": rows}, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(target, target.stat().st_size)


if __name__ == "__main__":
    main()
