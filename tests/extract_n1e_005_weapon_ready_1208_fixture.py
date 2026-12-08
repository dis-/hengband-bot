"""Extract tests/fixtures/n1e-005-weapon-ready-1208.json.xz (tests/test_n1e_005_weapon_ready_1208_recorded.py).

Source: n1-e life-005 (zombie Magic-Eater Lv9, build bot-4121f48f9), the incident capture of the
2026-12-08 17:07:36 stop town:blocked:survival:combat_weapon_ready
(``jsonlog/incidents-n1e-005-170740``, read-only).  The capture has no town-arrival checkpoint;
kept:

- ``boards``: state.jsonl.gz rows by index: 11 the Black Market's page before the second Stone to
  Mud purchase of the tail (turn 639229, 7,595 gold), 76 the stop board (turn 642270, the
  Outpost's inn entrance after the last Morivant trip);
- ``decisions``: (sequence, turn, key, reason, gold, wanted purchase name, its price) of every row
  of bot-decisions.jsonl.gz (111 rows, 17:07:04-17:07:36);
- ``absorbed``: (turn, message) of the state rows whose messages report an absorption;
- ``stdout_tail``: the last two lines of bot-stdout.log (the town end's mining close and the stop);
- ``checkpoint``: the policy-state.json fields the test reads (17:07:12): the staff sequence's
  absorption record, ``_town_visit_epoch``, ``_fundraising_mode``, ``_mining_hands_returned``.

    python tests/extract_n1e_005_weapon_ready_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1e-005-170740")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-005-weapon-ready-1208.json.xz"
BOARDS = (11, 76)


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    states = _rows("state.jsonl.gz")
    decisions = []
    for row in _rows("bot-decisions.jsonl.gz"):
        wanted = (row.get("shop_selector") or {}).get("wanted_purchase") or {}
        decisions.append([row["decision_sequence"], row["turn"], row["key"], row["reason"],
                          row["player"]["gold"], wanted.get("name"), wanted.get("price")])
    absorbed = [[row["turn"], message] for row in states for message in row.get("messages") or ()
                if "取り込んだ" in message]
    stdout = (ROOT / "bot-stdout.log").read_text(encoding="utf-8").splitlines()
    with gzip.open(ROOT / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        checkpoint = json.load(stream)
    modes = checkpoint["modes_and_latches"]
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "decisions": decisions,
        "absorbed": absorbed,
        "stdout_tail": stdout[-2:],
        "checkpoint": {
            "created_at": checkpoint["created_at"],
            "absorbed": checkpoint["state"]["_me_staff_sequence"]["absorbed"],
            "_town_visit_epoch": modes["_town_visit_epoch"],
            "_fundraising_mode": modes["_fundraising_mode"],
            "_mining_hands_returned": modes["_mining_hands_returned"],
        },
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
