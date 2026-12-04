"""Extract tests/fixtures/n1c-229-attack-haste-1204/ (tests/test_n1c_229_attack_haste_1204_recorded.py).

Source: n1-c life-229 (zombie Magic-Eater Lv40, max HP 776, permanent speed +3), killed on
Angband 88F at 2026-12-04 01:18 (the Autodump), soon after the town's Recall landed it there
(turn 3812871).  Read-only copies in
C:/hengband-backups/pdca/captures/n1c-229-attack-haste-1204/ (cut on the viewing server from
~/hengbot-soak/n1-c/life-229/incident-captures/20261204-011813-player-death/):

  snapshots-current-decoded.jsonl
                       snapshots/snapshots-current.jsonl.gz, its gzip members decoded (the capture
                       copies the live file's 16 MB tail, so it starts inside a member)
  decision-tail.jsonl  the last 3 MB of decision-tail.jsonl (turn, reason, key)
  me-lists.json        the absorbed-power lists (``_me_device_lists``) of the capture's
                       town-arrival/policy.pkl (staff 3812136: Speed 42 (96%), *Destruction* 24
                       (93%), Teleportation 25, Cure Light Wounds 35)

Kept: the 88F floor visit from the landing to the last decided board (5 boards), the live decision
of each and the lists.

    python tests/extract_n1c_229_attack_haste_1204_fixture.py
"""
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-229-attack-haste-1204")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-229-attack-haste-1204"
FIRST, LAST = 3812871, 3812905


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    with open(ROOT / "snapshots-current-decoded.jsonl", encoding="utf-8") as source:
        for line in source:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST:
                boards[row["turn"]] = row
    decided = {}
    with open(ROOT / "decision-tail.jsonl", encoding="utf-8", errors="replace") as source:
        for line in source:
            if not line.startswith("{"):
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if FIRST <= row["turn"] <= LAST and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    assert sorted(decided) == sorted(boards), (sorted(decided), sorted(boards))
    rows = [boards[turn] for turn in sorted(boards)]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    lists = json.loads((ROOT / "me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
