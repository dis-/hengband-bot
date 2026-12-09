"""Extract tests/fixtures/n1b-443-junk-sweep-1209/.

Source (copied read-only from the soak server, kept in the worktree's ignored
jsonlog/incidents-n1b-443-junk-sweep-1209/raw/): n1-b life-443's town-arrival checkpoint of
2026-12-09 20:20:06 (Magic-Eater Lv34, the Outpost, build bot-8cd837ccb;
jsonlog/town-arrival/20261209-202006.355601349-turn7729465/) and the decision log's rows of
20:18-20:43 (``decisions-2018.jsonl.gz``).

Journal row 93 is the visit's Black Market page with a Staff of *Destruction* at 77,921 and
8,525 gold; row 94 asks the Home census (``~9``) and row 95 delivers it (198 stacks): from
there the fund sold one Home piece a round trip until the server retired the character at
20:43:09.  The fixture keeps journal rows 0-95 with the checkpoint and the sidecar files
(tests/support/town_arrival_fixture.extract) and ``decisions.json.xz``: per decision row of the
visit (time >= 20:20:09) its time, sequence, reason, key, gold, pack use and the two measured
phases (``choose_key_ms``, ``facts_ms``) -- the recording the test pins.

    python tests/extract_n1b_443_junk_sweep_1209_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = (Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1b-443-junk-sweep-1209"
          / "raw")
VISIT = SOURCE / "cap" / "town-arrival"
DECISIONS = SOURCE / "decisions-2018.jsonl.gz"
TARGET = Path(__file__).with_name("fixtures") / "n1b-443-junk-sweep-1209"
ROWS = 96
ARRIVAL = "2026-12-09T20:20:09"


def decision_rows() -> list:
    rows = []
    with gzip.open(DECISIONS, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["time"] < ARRIVAL:
                continue
            timing = row.get("timing") or {}
            rows.append({
                "time": row["time"], "sequence": row["decision_sequence"],
                "reason": row["reason"], "key": row["key"],
                "gold": row["player"]["gold"], "inventory": row["inventory"],
                "choose_key_ms": timing.get("choose_key_ms"), "facts_ms": timing.get("facts_ms"),
            })
    return rows


def main() -> None:
    extract(VISIT, TARGET, ROWS, frozenset({"_loadout_report_path", "_equipment_journal_path",
                                            "_purchase_source_journal_path"}))
    (TARGET / "decisions.json.xz").write_bytes(lzma.compress(
        json.dumps(decision_rows(), ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
