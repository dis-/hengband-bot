"""Extract tests/fixtures/n1c-230-landing-death-1204/ (tests/test_n1c_230_landing_death_1204_recorded.py).

Source: n1-c life-230 (zombie Magic-Eater Lv39, max HP 613, permanent speed +0, build
bot-a3cd4d69f), killed on Angband 89F at 2026-12-04 09:15:17 by グレーター・バルログ (the
Autodump), turn 4017761, 310 game turns after the town's Recall landed it there.  Read-only copies
in C:/hengband-backups/pdca/captures/n1c-230-landing-death-1204/ (cut on the viewing server from
~/hengbot-soak/n1-c/life-230/):

  snapshots-current-decoded.jsonl
                       incident-captures/20261204-091517-player-death/snapshots/
                       snapshots-current.jsonl.gz, its gzip members decoded (the capture copies
                       the live file's 16 MB tail, so it starts inside a member)
  bot-decisions-tail.jsonl
                       the last 30 MB of jsonlog/bot-decisions.jsonl (turn, reason, key)
  me-lists.json        the absorbed-power lists (``_me_device_lists``) of the capture's
                       town-arrival/policy.pkl (4014198; the snapshot log does not carry them):
                       Speed 35/36 (95%), *Destruction* 19/21 (87%), Teleportation 38,
                       Cure Light Wounds 44

Kept: the 89F floor visit from its first board (the Recall's landing, 4017451) to the death, the
last board of every game turn the bot decided on, the live decision of each and the lists.

    python tests/extract_n1c_230_landing_death_1204_fixture.py
"""
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-230-landing-death-1204")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-230-landing-death-1204"
FIRST, LAST = 4017451, 4017761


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
    with open(ROOT / "bot-decisions-tail.jsonl", encoding="utf-8", errors="replace") as source:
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
