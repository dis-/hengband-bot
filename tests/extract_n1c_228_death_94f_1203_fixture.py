"""Extract tests/fixtures/n1c-228-death-94f-1203/ (tests/test_unseen_pressure_1203_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv50, max HP 990, speed +25, build bot-7f5381c42),
killed on Angband 94F at 2026-12-03 15:45:58 by 遍在する意識『岩倉玲音』 (the Autodump), turn
42601031.  Read-only copies in C:/hengband-backups/pdca/captures/n1c-228-death-94f-1203/ (cut on
the viewing server from ~/hengbot-soak/n1-c/life-228/):

  incident-captures/20261203-154558-player-death/snapshots/snapshots-current.jsonl.gz
                       the player_turn boards (the floor visit from its arrival, 42600782)
  bot-decisions-tail.jsonl
                       the last 3 MB of jsonlog/bot-decisions.jsonl (turn, reason, key)
  me-lists.json        the absorbed-power lists (``_me_device_lists``) of the capture's
                       town-arrival/policy.pkl (42555221; the snapshot log does not carry them):
                       *Destruction* 45/50, Teleportation 87, Cure Light Wounds 52

Kept: the 94F floor visit from its first board to the death, the first board of every game turn
the bot decided on, the live decision of each and the lists.

    python tests/extract_n1c_228_death_94f_1203_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-228-death-94f-1203")
SNAPSHOTS = ROOT / "incident-captures/20261203-154558-player-death/snapshots/snapshots-current.jsonl.gz"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-death-94f-1203"
FIRST, LAST = 42600782, 42601031


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    with gzip.open(SNAPSHOTS, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if (row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST
                    and row["turn"] not in seen):
                seen.add(row["turn"])
                boards.append(row)
    decided = {}
    with open(ROOT / "bot-decisions-tail.jsonl", encoding="utf-8") as source:
        for line in source:
            if not line.startswith("{"):
                continue
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    assert sorted(decided) == [board["turn"] for board in boards]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    lists = json.loads((ROOT / "me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
