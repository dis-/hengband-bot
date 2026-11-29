"""Extract tests/fixtures/n1b-423-echizen-death-1129/ (tests/test_n1b_423_echizen_death_1129_recorded.py).

Source: n1-b life-423 (Klackon Magic-Eater CL42, HP 757, speed +4 permanent +10 hasted, killed on
Angband 90F by せっかくだから『コンバット越前』 2026-11-29 16:56:42), read-only copies in
C:/hengband-backups/pdca/captures/n1b-423-echizen-death-1129/:

  snapshots-current-decoded.jsonl.gz
                       the incident capture 20261129-165642-player-death's live snapshot log (its
                       16 MiB tail, the gzip members decoded from the first whole one)
  decision-tail.jsonl  that capture's decision tail
  me-device-lists-8920721.json
                       the absorbed-power lists of the town-arrival checkpoint
                       20261129-165000 (policy ``_me_device_lists``)

Kept: the player-turn boards of the 90F floor from its arrival (8970549) to the death board
(8970693), their live (turn, reason, key) and the lists.

    python tests/extract_n1b_423_echizen_death_1129_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-423-echizen-death-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-echizen-death-1129"
FIRST, LAST = 8970549, 8970693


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
    _xz(FIXTURE / "me-device-lists.json.xz",
        (ROOT / "me-device-lists-8920721.json").read_text(encoding="utf-8"))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
