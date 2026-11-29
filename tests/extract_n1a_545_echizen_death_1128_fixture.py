"""Extract tests/fixtures/n1a-545-echizen-death-1128/ (tests/test_n1a_545_echizen_death_1128_recorded.py).

Source: n1-a life-545 (Amberite Rogue CL42, HP 865, speed +11 permanent +10 hasted, no shard
resistance, killed on Angband 90F by せっかくだから『コンバット越前』 2026-11-28 22:51:45), read-only
copies in C:/hengband-backups/pdca/captures/n1a-545-echizen-death-1128/:

  snapshots-current-decoded.jsonl.gz
                       the incident capture 20261128-225145-player-death's live snapshot log (its
                       16 MiB tail, the gzip members decoded from the first whole one)
  decision-tail.jsonl  that capture's decision tail

Kept: the player-turn boards from 8584400 to the death board (8584556) and their live (turn,
reason, key).

    python tests/extract_n1a_545_echizen_death_1128_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1a-545-echizen-death-1128")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-545-echizen-death-1128"
FIRST, LAST = 8584400, 8584556


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    with gzip.open(ROOT / "snapshots-current-decoded.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-90f.jsonl.xz", "\n".join(boards) + "\n")
    decided = {}
    for line in (ROOT / "decision-tail.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if FIRST <= (row.get("turn") or 0) <= LAST:
            decided[row["turn"]] = (row["turn"], row.get("reason"), row.get("key"))
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
