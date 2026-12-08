"""Extract tests/fixtures/tier-hold-sleeper-1208/ (tests/test_tier_hold_sleeper_1208.py).

Source: the coordinator's evidence of 2026-12-08, the decision rows of n1-c life-232 (zombie
Magic-Eater Lv49, Angband 90F, 07:24:36-07:24:40) from the floor
arrival to the first ``deep-t1:leave-no-safe-approach``:

  C:/hengband/bot-client/jsonlog/incidents-ring-hunt-leave-1208/n1c232-weak-t1-leave.jsonl.gz

Kept: for the yeek nest's floor visit, each row's turn, HP, reason, ``threat_tiers`` tier,
``deep_t1`` verdict, monsters (index, race, name) and decided sides.  The rows hold no board.

    python tests/extract_tier_hold_sleeper_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband/bot-client/jsonlog/incidents-ring-hunt-leave-1208/n1c232-weak-t1-leave.jsonl.gz")
FIXTURE = Path(__file__).with_name("fixtures") / "tier-hold-sleeper-1208" / "n1c232-yeek-nest-rows.json.xz"
FIRST, LAST = 5428771, 5428839


def main():
    kept = []
    with gzip.open(SOURCE, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if not FIRST <= row["turn"] <= LAST:
                continue
            tiers = row.get("threat_tiers") or {}
            kept.append({
                "turn": row["turn"], "hp": row["player"]["hp"], "reason": row["reason"],
                "tier": tiers.get("tier"), "deep_t1": tiers.get("deep_t1"),
                "monsters": [[m["index"], m["race_id"], m["name"]] for m in tiers.get("monsters", [])],
                "decided": [[d["index"], d["tier"], d["leave"]] for d in tiers.get("decided", [])],
            })
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_bytes(lzma.compress(json.dumps(kept, ensure_ascii=False).encode("utf-8"), preset=9))


if __name__ == "__main__":
    main()
