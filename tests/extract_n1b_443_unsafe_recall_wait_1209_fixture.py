"""Extract tests/fixtures/n1b-443-unsafe-recall-wait-1209.json.xz (tests/test_n1b_443_unsafe_recall_wait_1209_recorded.py).

Source: ``jsonlog/incidents-n1b-443-010951`` (n1-b life-443, Mind Flayer Magic-Eater Lv28, build
bot-7f18df9a8, town:blocked:stage-deadline:departure 2026-12-09 01:09, turn 4184036; the first stop
of 01:08 in ``first/``; read-only).  The capture has no town-arrival checkpoint.  Kept:

- ``boards``: state.jsonl.gz rows 30-35 (the restarted process's waits at (32,90), turns
  4183074-4183118) and 121 (the board of the stop);
- ``decisions``: (sequence, turn, key, reason) of both captures' bot-decisions.jsonl.gz;
- ``telemetry``: the stop's previous row (the last wait): over_extension, departure_block.failed,
  arbiter, procurement_requirements, fundraising, and whether its progress vectors carry the
  armed rumor work (``('guardian-rumor', gold)``);
- ``checkpoint``: policy-state.json's ``_me_staff_sequence.absorbed`` and ``_town_store_attempted``.

    python tests/extract_n1b_443_unsafe_recall_wait_1209_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

CAPTURE = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-443-010951")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-443-unsafe-recall-wait-1209.json.xz"
BOARDS = (30, 31, 32, 33, 34, 35, 121)


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _decisions(path):
    return [[row["decision_sequence"], row["turn"], row["key"], row["reason"]]
            for row in _rows(path) if "reason" in row]


def main():
    states = _rows(CAPTURE / "state.jsonl.gz")
    rows = [row for row in _rows(CAPTURE / "bot-decisions.jsonl.gz") if "reason" in row]
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        checkpoint = json.load(stream)
    last_wait = rows[-2]
    armed = sum("('guardian-rumor', 3302)" in json.dumps(row.get("town_idle_d0"), ensure_ascii=False)
                for row in rows)
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "decisions": _decisions(CAPTURE / "bot-decisions.jsonl.gz"),
        "first_decisions": _decisions(CAPTURE / "first" / "bot-decisions.jsonl.gz"),
        "telemetry": {
            "over_extension": last_wait["over_extension"],
            "departure_failed": last_wait["departure_block"]["failed"],
            "arbiter": last_wait["arbiter"],
            "procurement_requirements": last_wait["procurement_requirements"],
            "fundraising": last_wait["fundraising"],
            "offer_line": last_wait["town_work"][0]["work"]["line"],
            "offer_work_id": last_wait["town_work"][0]["work"]["work_id"],
            "rows_with_armed_rumor": armed,
        },
        "checkpoint": {
            "absorbed": checkpoint["state"]["_me_staff_sequence"]["absorbed"],
            "store_attempted": checkpoint["modes_and_latches"]["_town_store_attempted"],
        },
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True, ensure_ascii=False)
                                      .encode("utf-8", errors="surrogateescape"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
