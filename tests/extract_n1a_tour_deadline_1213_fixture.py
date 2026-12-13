"""Extract tests/fixtures/n1a-tour-deadline-1213/ (tests/test_n1a_tour_deadline_1213.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 18.4M gold, build bot-357b4a89a), the stop capture of
2026-12-13 22:09:42 (owner-halt ``town:blocked:stage-deadline:buy``), copied read-only to the
scratchpad ``n1a-deadline-220942/``.  Its decision log holds the whole town visit, decisions
3082-3158 (22:08:39-22:09:41); the capture has no town-arrival checkpoint, so the rows are kept
as the decision log recorded them: the key, the reason, the visit's stage trace (``visit_stage``),
the work state's recorded parts (the gold, the pack's used slots), the open store, the errands'
records (``cross_town_shopping`` and its ``bm_tour``) after the decision, and the town, read
from the inn legs (``town:cross-town-*:travel-N`` with the inn's key ``<n>m<letter>``) starting
from the circuit's trigger town 2.

    python -I tests/extract_n1a_tour_deadline_1213_fixture.py <capture directory>
"""
import gzip
import json
import re
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-tour-deadline-1213"
FIRST, LAST = 3082, 3158
FIRST_TOWN = 2  # cross_town_shopping.trigger_town_id
INN_KEY = re.compile(r"^\dm[a-z]$")
TRAVEL = re.compile(r"^town:cross-town-(?:shopping|bm-tour):travel-(\d+)$")
CROSS_TOWN_FIELDS = ("trigger_town_id", "candidate_order", "tried_towns", "target_town_id")
BM_TOUR_FIELDS = ("armed", "origin", "seen", "arrived", "target", "closed", "why")


def rows(capture: Path) -> list[dict]:
    kept = []
    town = FIRST_TOWN
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            sequence = record.get("decision_sequence")
            if sequence is None or not FIRST <= sequence <= LAST:
                continue
            shopping = record.get("cross_town_shopping") or {}
            tour = shopping.get("bm_tour")
            stage = record.get("visit_stage") or {}
            kept.append({
                "sequence": sequence,
                "key": record["key"],
                "reason": record["reason"],
                "town": town,
                "gold": record["player"]["gold"],
                "inventory_used": record["inventory"]["used"],
                "store_type": record.get("store_type"),
                "visit_stage": {name: stage.get(name) for name in ("stage", "decisions", "interrupts")},
                "cross_town": ({name: shopping[name] for name in CROSS_TOWN_FIELDS}
                               if "trigger_town_id" in shopping else None),
                "bm_tour": {name: tour[name] for name in BM_TOUR_FIELDS} if tour else None,
            })
            travel = TRAVEL.match(record["reason"] or "")
            if travel and INN_KEY.match(record["key"]):
                town = int(travel.group(1))
    return kept


def main():
    capture = Path(sys.argv[1])
    kept = rows(capture)
    assert [row["sequence"] for row in kept] == list(range(FIRST, LAST + 1)), "gap in the visit"
    FIXTURE.mkdir(parents=True, exist_ok=True)
    out = FIXTURE / "visit.json"
    out.write_text(json.dumps({"source": "n1-a life-546 2026-12-13 22:09:42 stop capture",
                               "rows": kept}, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(out, out.stat().st_size, len(kept))


if __name__ == "__main__":
    main()
