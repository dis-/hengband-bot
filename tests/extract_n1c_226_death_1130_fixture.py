"""Extract tests/fixtures/n1c-226-death-1130/ (tests/test_n1c_226_death_1130_recorded.py).

Source: n1-c life-226 (Zombie Magic-Eater CL38, HP 843, killed on Angband 84F by
グレート・ヘル・ワイアーム 2026-11-30 07:17:27), read-only copies in
C:/hengband-backups/pdca/captures/n1c-226-death-1130/:

  incident-captures/20261130-071726-player-death/snapshots/snapshots-current.jsonl.gz
                       the incident capture's live snapshot log (its tail)
  jsonlog/bot-decisions.jsonl
                       the live decision log
  me-device-lists-4909601.json
                       the absorbed-power lists of the town-arrival checkpoint
                       20261130-...-turn4909601 (policy ``_me_device_lists``)

Kept: the player-turn boards of the 84F floor from its arrival (4951798) to the death board
(4952501), their live (turn, reason, key) and the lists.

    python tests/extract_n1c_226_death_1130_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-226-death-1130")
SNAPSHOTS = ROOT / "incident-captures/20261130-071726-player-death/snapshots/snapshots-current.jsonl.gz"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-226-death-1130"
FIRST, LAST = 4951798, 4952501


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    with gzip.open(SNAPSHOTS, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-84f.jsonl.xz", "\n".join(boards) + "\n")
    decided = {}
    with (ROOT / "jsonlog" / "bot-decisions.jsonl").open(encoding="utf-8") as source:
        for line in source:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if FIRST <= (row.get("turn") or 0) <= LAST:
                decided[row["turn"]] = (row["turn"], row.get("reason"), row.get("key"))
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    _xz(FIXTURE / "me-device-lists.json.xz",
        (ROOT / "me-device-lists-4909601.json").read_text(encoding="utf-8"))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
