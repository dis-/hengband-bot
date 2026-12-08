"""Extract tests/fixtures/n1e-004-stun-1208.json.xz (tests/test_n1e_004_stun_1208_recorded.py).

Source: n1-e life-004 (Zombie Magic-Eater CL44, build bot-4121f48f9), the death on Angband 90F
(2026-12-08 16:58, 「90階でプチモアイに殺された」), the incident capture
``jsonlog/incidents-n1e-004-165829`` (read-only).  Kept:

- ``boards``: state.jsonl.gz rows 24-59 (turns 4896167-4896305), every board from the last
  explore step before モアイの総大将『ヴァイフ』's first summons to the last decided board;
- ``decisions``: (turn, key, reason) of bot-decisions.jsonl.gz for those turns;
- ``absorbed``: the policy-state's ``_me_staff_sequence.absorbed`` (the absorbed staffs and
  wands with their charges; the capture holds no displayed power list);
- ``me_power_floor``: the policy-state's ``_me_power_floor`` (the floor's me_powers uses).

    python tests/extract_n1e_004_stun_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1e-004-165829")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-004-stun-1208.json.xz"
FIRST, LAST = 24, 59


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    boards = _rows("state.jsonl.gz")[FIRST:LAST + 1]
    turns = {board["turn"] for board in boards}
    decisions = [[row["turn"], row["key"], row["reason"]]
                 for row in _rows("bot-decisions.jsonl.gz") if row["turn"] in turns]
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
