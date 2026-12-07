"""Extract tests/fixtures/n1a-546-home-cap-live2-1208/ (tests/test_n1a_546_home_cap_live2_1208_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-cf1e6a8e6, the deploy of the supply cap's
release), the evidence of 2026-12-08 02:11 (``jsonlog/incidents-n1a-546-home-cap-live2-1208``,
read-only): the 30 decision records of the town visit's turns 15526380-15526760 (the state rows
had rotated: no board).  Kept (``decisions.json.xz``), one row a decision: the turn, the key, the
reason, the Home list's row count (``home_scan.item_count``), the Home visit report, the failed
departure readiness values and the town plan's stops.

    python tests/extract_n1a_546_home_cap_live2_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

SOURCE = (Path("C:/hengband/bot-client/jsonlog/incidents-n1a-546-home-cap-live2-1208")
          / "decisions-15526380-15526760.jsonl.gz")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-cap-live2-1208"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    kept = []
    with gzip.open(SOURCE, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            scan = row.get("home_scan") or {}
            block = row.get("departure_block") or {}
            kept.append({
                "turn": row["turn"], "key": row["key"], "reason": row["reason"],
                "home_rows": scan.get("item_count"),
                "home_visit_report": row.get("home_visit_report"),
                "departure_failed": block.get("failed"),
                "stops": (row.get("town_plan") or {}).get("stops"),
            })
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "decisions.json.xz").write_bytes(lzma.compress(
        json.dumps(kept, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
