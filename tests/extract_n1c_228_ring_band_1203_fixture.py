"""Extract tests/fixtures/n1c-228-ring-band-1203/ (tests/test_n1c_228_ring_band_1203_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv49-50, Angband 77F), live on build bot-06975e862,
2026-12-02 (turns 31202971 - 31205368): arrived on a down staircase at (5,183), the visit walked
and explored for 581 decisions under the escape's descent cooldown and ended in
``livelock:recall-escape`` to town.  Read-only copies in
C:/hengband-backups/pdca/captures/deep-forced-recall-1202/ (cut from a live tail of
~/hengbot-soak/n1-c/life-228/state.jsonl and the bot-decisions rows on the viewing server):

  dfr-ev-31205368-boards.jsonl.gz  the player_turn boards of the 77F visit
  dfr-ev-31205368-rows.jsonl.gz    its bot-decisions rows (turn, floor, reason, key, position)
  dfr-me-lists.json                the absorbed-power lists of an earlier checkpoint of the life

Kept: the first ``KEPT`` decided boards (one per decided turn), their live (turn, reason, key),
the last live row and the lists.

And the band floor of the same capture: Angband 87F (turns of dfr-ev-31465507-*, 166 decided
boards, 4 of them the emergency ladder's *Destruction*), every decided board and its live row, in
tests/fixtures/n1c-228-band-destruction-1203/.

    python tests/extract_n1c_228_ring_band_1203_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-forced-recall-1202")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-ring-band-1203"
BAND = Path(__file__).with_name("fixtures") / "n1c-228-band-destruction-1203"
KEPT = 120


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _cut(event, floor, kept, directory, name):
    directory.mkdir(parents=True, exist_ok=True)
    decided, last = {}, None
    with gzip.open(ROOT / f"dfr-ev-{event}-rows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["f"] == floor:
                decided.setdefault(row["turn"], (row["turn"], row["r"], row["k"]))
                last = (row["turn"], row["r"], row["k"])
    boards, seen = [], set()
    with gzip.open(ROOT / f"dfr-ev-{event}-boards.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if (row.get("type") == "player_turn" and row["turn"] in decided
                    and row["turn"] not in seen and len(boards) < kept):
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    live = sorted(decided[turn] for turn in seen)
    _xz(directory / name, "\n".join(boards) + "\n")
    _xz(directory / "live-decisions.json.xz", json.dumps({"kept": live, "last": last}, ensure_ascii=False))
    lists = json.loads((ROOT / "dfr-me-lists.json").read_text(encoding="utf-8"))
    _xz(directory / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(live), sorted((path.name, path.stat().st_size) for path in directory.iterdir()))


def main():
    _cut(31205368, [1, 77, 0], KEPT, FIXTURE, "boards-77f.jsonl.xz")
    _cut(31465507, [1, 87, 0], 10 ** 6, BAND, "boards-87f.jsonl.xz")


if __name__ == "__main__":
    main()
