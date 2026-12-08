"""Extract tests/fixtures/n1e-006-rumor-wait-1208.json.xz (tests/test_n1e_006_rumor_wait_1208_recorded.py).

Source: ``jsonlog/incidents-n1e-006-221402`` (n1-e life-006, Mind Flayer Magic-Eater Lv24,
bot-8d51ddbc3, town:blocked:repetition 2026-12-08 22:14:02, turn 1069107; read-only).  The capture
has no town-arrival checkpoint.  Kept:

- ``boards``: state.jsonl.gz rows by index: 44 the skill list (``~f``), 66 the Black Market page
  after the 魔力復活の薬 purchase, 67-71 the town boards of the step-off and the first waits, 114 the
  board of the halt;
- ``decisions``: (sequence, turn, key, reason, gold) of bot-decisions.jsonl.gz from the town arrival
  (turn 1067727) to the halt (rows without a ``reason`` skipped);
- ``telemetry``: what the wait rows recorded of the departure's equipment and the hands
  (equipment_optimization, retention_reservations of the hands, arbiter, procurement_requirements);
- ``checkpoint``: policy-state.json's ``_me_staff_sequence.absorbed``, ``_town_visit_purchase_record``,
  ``_mining_hands_returned``, ``_rumor``-relevant progress and ``_town_errand_plan``.

    python tests/extract_n1e_006_rumor_wait_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

CAPTURE = Path("C:/hengband/bot-client/jsonlog/incidents-n1e-006-221402")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-006-rumor-wait-1208.json.xz"
BOARDS = (44, 66, 67, 68, 69, 70, 71, 114)
ARRIVAL_TURN = 1067727
WAIT_ROW_TURN = 1069084


def _rows(name):
    with gzip.open(CAPTURE / name, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    states = _rows("state.jsonl.gz")
    rows = [row for row in _rows("bot-decisions.jsonl.gz") if "reason" in row]
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        checkpoint = json.load(stream)
    wait = next(row for row in rows if row["turn"] == WAIT_ROW_TURN)
    equipment = wait["equipment_optimization"]
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "decisions": [[row["decision_sequence"], row["turn"], row["key"], row["reason"],
                       row["player"]["gold"]] for row in rows if row["turn"] >= ARRIVAL_TURN],
        "telemetry": {
            "transaction_actions": equipment["transaction_actions"],
            "equipment_transaction": equipment["equipment_transaction"],
            "home_route_projection": equipment["home_route_projection"],
            "hands_reservations": [row for row in wait["retention_reservations"]
                                   if row["branch"].startswith("slot-lending")],
            "arbiter": wait["arbiter"],
            "procurement_requirements": wait["procurement_requirements"],
            "fundraising": wait["fundraising"],
        },
        "checkpoint": {
            "absorbed": checkpoint["state"]["_me_staff_sequence"]["absorbed"],
            "purchase_record": checkpoint["modes_and_latches"]["_town_visit_purchase_record"],
            "mining_hands_returned": checkpoint["modes_and_latches"]["_mining_hands_returned"],
            "fundraising_mode": checkpoint["modes_and_latches"]["_fundraising_mode"],
            "town_errand_plan": checkpoint["state"]["_town_errand_plan"],
        },
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True, ensure_ascii=False)
                                      .encode("utf-8"), preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
