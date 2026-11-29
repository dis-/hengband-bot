"""Extract tests/fixtures/kill-drops-1129/ (tests/test_kill_drops_1129_recorded.py).

Source: read-only copies of the viewing server's logs in
C:/hengband-backups/pdca/captures/drops-before-destruction-1129/:

  n1c-225-snapshots-8406600-8407230.jsonl.gz
                                  n1-c life-225 ``snapshots-20261129-134246-088d6f.jsonl.gz``,
                                  the rows of turns 8406600-8407230: Angband 94F from its
                                  arrival (8406640) to the descent (8407220)
  n1c-225-decisions-8406600-8407230.jsonl.gz
                                  the same turns of ``jsonlog/bot-decisions.jsonl*``
  n1c-225-snapshots-9070700-9071090.jsonl.gz, n1c-225-decisions-9070700-9071090.jsonl.gz
                                  the same of Angband 95F (9070710-9071082: the dragons' kills,
                                  the loot, the pack-full Recall and its wait)
  n1b-423-snapshots-5485280-5485770.jsonl.gz, n1b-423-decisions-5485280-5485770.jsonl.gz
                                  n1-b life-423 Angband 48F (5485291-5485753: the emergency
                                  ladder's *Destruction* among eleven hostiles in view)
  n1c-225-me-device-lists-9258071.json, n1b-423-me-device-lists-8510855.json
                                  the absorbed-power lists (policy.pkl ``_me_device_lists``) of the
                                  lives' newest town-arrival checkpoints when copied (turns 9258071
                                  and 8510855)

Kept: the player-turn boards, the live (turn, reason, key) and the lists, xz-compressed.

    python tests/extract_kill_drops_1129_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/drops-before-destruction-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "kill-drops-1129"
FLOORS = {
    "c225-94f": ("n1c-225", "8406600-8407230", 8406640, 8407220),
    "c225-95f": ("n1c-225", "9070700-9071090", 9070710, 9071082),
    "b423-48f": ("n1b-423", "5485280-5485770", 5485291, 5485753),
}
LISTS = {"n1c-225": "n1c-225-me-device-lists-9258071.json",
         "n1b-423": "n1b-423-me-device-lists-8510855.json"}


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(exist_ok=True)
    for floor, (life, span, first, last) in FLOORS.items():
        boards = []
        with gzip.open(ROOT / f"{life}-snapshots-{span}.jsonl.gz", "rt", encoding="utf-8") as source:
            for line in source:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("type") == "player_turn" and first <= row["turn"] <= last:
                    boards.append(json.dumps(row, ensure_ascii=False))
        _xz(FIXTURE / f"boards-{floor}.jsonl.xz", "\n".join(boards) + "\n")
        decided = []
        with gzip.open(ROOT / f"{life}-decisions-{span}.jsonl.gz", "rt", encoding="utf-8") as source:
            for line in source:
                row = json.loads(line)
                if first <= row["turn"] <= last:
                    decided.append([row["turn"], row["reason"], row["key"]])
        _xz(FIXTURE / f"live-{floor}.json.xz", json.dumps(decided, ensure_ascii=False))
    for life, name in LISTS.items():
        _xz(FIXTURE / f"me-device-lists-{life}.json.xz", (ROOT / name).read_text(encoding="utf-8"))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
