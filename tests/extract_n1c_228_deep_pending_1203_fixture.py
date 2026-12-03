"""Extract tests/fixtures/n1c-228-deep-pending-1203/ (tests/test_deep_t1_pending_1203_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv50, HP 1006-1028, speed +12, +22 hasted, Angband
86-90F), live on build bot-6680a7f3a, 2026-12-03 05:5x-06:18.  Read-only copies in
C:/hengband-backups/pdca/captures/deep80-regress-1203/ (cut on the viewing server from
~/hengbot-soak/n1-c/life-228/state.jsonl and jsonlog/bot-decisions.jsonl*):

  boards-a.jsonl.gz  the player_turn boards of state.jsonl's live tail (turns 39016186 - 39030112)
  rows-a.jsonl.gz    the bot-decisions rows of the same stretch (turn, floor, reason, key, verdict)
  me-lists.json      the absorbed-power lists of life-228 (2026-12-02, the deep-leave-churn-1202
                     capture's; the counts are not asked by the boards kept)

Kept: four floor visits, each from its first board to its first LEAVE board of the live run,
one board per decided turn, their live (turn, reason, key) and the lists:

  90F from 39028364 to 39028925  アンバーの強者『ジェラード』 awake 35 off, no cast
  89F from 39028938 to 39028947  『シアエガ』 awake 55 off, casts 412 a player turn (HP 1023)
  88F from 39029293 to 39029301  金色の怪人『ワッハマン』 awake 25 off, no cast
  86F from 39029886 to 39029897  禁断の護り手 / 変幻の魔公 x6 / クトゥルフの落とし子 awake 14-25 off,
                                 the spawn's casts 1088 a player turn (HP 1028)

    python tests/extract_n1c_228_deep_pending_1203_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep80-regress-1203")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-deep-pending-1203"
VISITS = ((39028364, 39028925), (39028938, 39028947), (39029293, 39029301), (39029886, 39029897))


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _kept(turn):
    return any(first <= turn <= last for first, last in VISITS)


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with gzip.open(ROOT / "rows-a.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if _kept(row["turn"]) and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["r"], row["k"])
    boards, seen = [], set()
    with gzip.open(ROOT / "boards-a.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if (row.get("type") == "player_turn" and row["turn"] in decided
                    and row["turn"] not in seen):
                seen.add(row["turn"])
                boards.append(row)
    boards.sort(key=lambda row: row["turn"])
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz",
        json.dumps(sorted(decided[row["turn"]] for row in boards), ensure_ascii=False))
    lists = json.loads((ROOT / "me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
