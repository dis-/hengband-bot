"""Extract tests/fixtures/n1a-550-finale-tidy-1225/ (tests/test_n1a_550_finale_tidy_1225_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50, Angband recall depth 95), its town arrival of
2026-12-25 17:44:37 (turn 22268642), a read-only copy (scp).  Kept: the arrival's live policy, the
first ``ROWS`` journal rows (row 17 brings the Home list), the sidecars but the journals no decision
of these rows reads, and the first page each store showed in the visit (pages.json.xz).

    python tests/extract_n1a_550_finale_tidy_1225_fixture.py
"""
import tests  # noqa: F401 -- isolate live runtime files

import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract
from hengbot.model import STORE_HOME

VISIT = Path("C:/hengband-backups/pdca/n1a-550-spell-finale-prep-1225/now/town-arrival/"
             "20261225-174437.749354814-turn22268642")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-finale-tidy-1225"
ROWS = 18
LEFT_OUT = frozenset({"_purchase_source_journal_path", "_overweight_surplus_record_path",
                      "_loadout_memory_path", "_loadout_report_path", "_home_disposal.history_path"})


def pages() -> dict:
    found = {}
    for line in gzip.decompress((VISIT / "journal.jsonl.gz").read_bytes()).splitlines():
        row = json.loads(line)
        for text in [*row["inputs"], row["line"]]:
            store = (json.loads(text) if text else {}).get("store")
            if store and store["store_type"] != STORE_HOME and not store.get("page_top"):
                found[str(store["store_type"])] = store
    return found


if __name__ == "__main__":
    extract(VISIT, FIXTURE, ROWS, LEFT_OUT)
    (FIXTURE / "pages.json.xz").write_bytes(lzma.compress(
        json.dumps(pages(), ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))
