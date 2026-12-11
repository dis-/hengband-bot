"""Extract tests/fixtures/n1a-546-staff-acquire-1211/ (tests/test_n1a_546_staff_acquire_1211_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 14.69M gold, no Staff of *Destruction* since
2026-12-06), the town-arrival checkpoint of 2026-12-11 17:21:34 (turn 19589102, town 0) of the
viewing server's ``~/hengbot-soak/n1-a/life-546/jsonlog/town-arrival/``, copied read-only on
2026-12-11 to the worktree's untracked ``jsonlog/incidents-n1a-546-staff-acquire-1211/ta-1721/``:
the checkpoint, its 29 journal rows (the Home full, the stores observed, the Black Market's page of
52 rows with no staff, the forced departure town:repetition-depart:recall) and its sidecars.

Kept: the checkpoint, the journal and the sidecars (tests/support/town_arrival_fixture.extract), and
``boards.json.xz``: for each town the journal entered, the latest page of each store and the first
board the town showed, and the ``~9`` Home list the journal shows (None when the visit made none).

    python tests/extract_n1a_546_staff_acquire_1211_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-staff-acquire-1211"
VISIT = SOURCE / "ta-1721"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-staff-acquire-1211"
ROWS = 29
# The large ledgers the restored policy does not read for this visit.
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def _boards(visit: Path) -> dict:
    pages, towns, knowledge = {}, {}, None
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for entry in map(json.loads, stream):
            for line in [*entry["inputs"], *([entry["line"]] if entry["line"] else [])]:
                row = json.loads(line)
                if row.get("type") == "knowledge":
                    knowledge = row
                    continue
                if "player" not in row or "inventory" not in row:
                    continue
                town = str(row["floor"].get("town_id", 0)) if isinstance(row.get("floor"), dict) else "0"
                towns.setdefault(town, row)
                if row.get("store"):
                    pages.setdefault(town, {})[str(row["store"]["store_type"])] = row["store"]
    return {"pages": pages, "towns": towns, "knowledge": knowledge}


def main() -> None:
    extract(VISIT, TARGET, ROWS, left_out=LEFT_OUT)
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        _boards(VISIT), ensure_ascii=False).encode("utf-8"), preset=PRESET))


if __name__ == "__main__":
    main()
