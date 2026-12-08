"""Extract tests/fixtures/n1e-006-landing-detect-1209.json.xz (tests/test_n1e_006_landing_detect_1209_recorded.py).

Source: n1-e life-006 (Zombie Magic-Eater CL31, build bot-7f18df9a8), the death on the Mountain
(dungeon 14) 42F (2026-12-09 00:26, killed by 大鷲), the incident capture
``jsonlog/incidents-n1e-006-002631`` (read-only).  Kept:

- ``boards``: state.jsonl.gz rows 108-118 (turns 1556521-1556619), the last fight boards, the
  escape's Teleportation (1556545), the four landing boards (1556556-1556586), the board the flock
  and the undead reached (1556598), the Recall (1556609) and its rest (1556619);
- ``decisions``: (turn, key, reason) of bot-decisions.jsonl.gz for those turns;
- ``absorbed``: the policy-state's ``_me_staff_sequence.absorbed`` (the absorbed staffs and
  wands with their charges; the capture holds no displayed power list);
- ``me_power_floor``: the policy-state's ``_me_power_floor`` (the floor's me_powers uses).

    python tests/extract_n1e_006_landing_detect_1209_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1e-006-002631")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-006-landing-detect-1209.json.xz"
FIRST, LAST = 108, 118


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    boards = _rows("state.jsonl.gz")[FIRST:LAST + 1]
    turns = {board["turn"] for board in boards}
    decisions = [[row["turn"], row["key"], row["reason"]]
                 for row in _rows("bot-decisions.jsonl.gz") if row["turn"] in turns and "reason" in row]
    with gzip.open(ROOT / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    data = {
        "boards": boards,
        "decisions": decisions,
        "absorbed": state["_me_staff_sequence"]["absorbed"],
        "me_power_floor": state["_me_power_floor"],
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
