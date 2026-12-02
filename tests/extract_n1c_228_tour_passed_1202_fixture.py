"""Extract tests/fixtures/n1c-228-tour-passed-1202/ (tests/test_deep_leave_tour_passed_1202_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv50, HP 1053, Angband 76F), live on build
bot-825a13bcc, 2026-12-02 22:07:15 - 22:07:29 (turns 34202292 - 34202429): under the
deep_t1_verdict LEAVE the stuck walk ``stuck:deep-walk`` went back and forth between (48,83) and
(49,82) and deep_turnback refused the second lap with ``stuck:deep-recall``.  Read-only copies in
C:/hengband-backups/pdca/captures/deep-leave-churn-1202/ (cut from a live tail of
~/hengbot-soak/n1-c/life-228/state.jsonl and the bot-decisions rows on the viewing server):

  dlc-76f-boards.jsonl.gz  the player_turn boards of turns 34202280 - 34202440
  dlc-76f-rows.jsonl.gz    the bot-decisions rows of the same turns (turn, floor, position, HP,
                           reason, key, verdict, the overextend ceiling 73)
  dlc-me-lists.json        the absorbed-power lists of an earlier checkpoint of the same life
                           (turn 31621372; the floor's own lists were not captured)

Kept: the 76F boards, one per decided turn, their live (turn, reason, key) and the lists.

    python tests/extract_n1c_228_tour_passed_1202_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-leave-churn-1202")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-tour-passed-1202"
FIRST, LAST = 34202292, 34202429


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with gzip.open(ROOT / "dlc-76f-rows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["f"] == [1, 76, 0]:
                decided.setdefault(row["turn"], (row["turn"], row["r"], row["k"]))
    boards, seen = [], set()
    with gzip.open(ROOT / "dlc-76f-boards.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and row["turn"] in decided and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-76f.jsonl.xz", "\n".join(boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    lists = json.loads((ROOT / "dlc-me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
