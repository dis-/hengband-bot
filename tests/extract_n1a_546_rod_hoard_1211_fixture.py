"""Extract tests/fixtures/n1a-546-rod-hoard-1211/ (tests/test_n1a_546_rod_hoard_1211_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, 14.47M gold, build bot-12ab94126), the incident capture
``~/hengbot-soak/n1-a/life-546/incident-captures/20261211-053933-town-blocked-stage-deadline-buy/``
of the viewing server, copied read-only on 2026-12-11 to the worktree's untracked
``jsonlog/incidents-n1a-546-rod-hoard-1211/town-arrival/``: the town-arrival checkpoint of 05:37:53
(turn 19498763, arrival in town 3), its 96 journal rows (the Home full, the stores observed, the
inn to town 0, a ration bought, the Black Market tour through towns 1-3 and the stop
town:blocked:stage-deadline:buy of 05:39:33 in town 3's General store) and its sidecars.

Kept: the checkpoint, the journal and the sidecars (tests/support/town_arrival_fixture.extract), and
``boards.json.xz``: for each town the journal entered, the latest page of each store and the first
board the town showed (its grid and the player's place), and the ``~9`` Home list of the visit
before (``EARLIER``).

    python tests/extract_n1a_546_rod_hoard_1211_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-rod-hoard-1211"
VISIT = SOURCE / "town-arrival"
# The visit before it (05:36:12, turn 19492967, ``~/hengbot-soak/n1-a/life-546/jsonlog/
# town-arrival/``), read only for its ``~9`` Home list (240 rows; the stopped visit made none).
EARLIER = SOURCE / "ta" / "20261211-053612.975195001-turn19492967"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-rod-hoard-1211"
ROWS = 96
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
    boards = _boards(VISIT)
    boards["knowledge"] = boards["knowledge"] or _boards(EARLIER)["knowledge"]
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        boards, ensure_ascii=False).encode("utf-8"), preset=PRESET))


if __name__ == "__main__":
    main()
