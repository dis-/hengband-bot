"""Extract tests/fixtures/n1a-550-departure-room-1228/ (test_n1a_550_departure_room_1228_recorded.py).

Source: n1-a life-550 (Chaos Warrior, the finale funds' dives), build bot-de91b0927, 2026-12-28, the
three town-arrival checkpoints the server still held, copied read-only from its
``~/hengbot-soak/n1-a/life-550/town-arrival/``: the visits of 06:39:51 (``first/``), 06:40:38
(``second/``) and 06:43:17 (``third/``, the one that left with 22 of 23 stacks).

``boards.json.xz``: the first page each store showed on the three visits, and their first ``~9``
Home list.

    PYTHONPATH=".;src;tests" python tests/extract_n1a_550_departure_room_1228_fixture.py <town-arrival dir>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

TARGET = Path(__file__).with_name("fixtures") / "n1a-550-departure-room-1228"
VISITS = {"first": ("20261228-063951.795871520-turn25159101", 30),
          "second": ("20261228-064038.026031232-turn25160303", 26),
          "third": ("20261228-064317.211115496-turn25163872", 71)}
HOME = 7
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})


def lines(visit, count):
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for _, text in zip(range(count), stream):
            row = json.loads(text)
            yield from (json.loads(line) for line in [*row["inputs"], row["line"]] if line)


def main() -> None:
    source = Path(sys.argv[1])
    TARGET.mkdir(parents=True, exist_ok=True)
    pages, knowledge = {}, None
    for name, (visit, count) in VISITS.items():
        extract(source / visit, TARGET / name, count, left_out=LEFT_OUT)
        for board in lines(source / visit, count):
            store = board.get("store")
            if store and store["store_type"] != HOME and not store.get("page_top"):
                pages.setdefault(str(store["store_type"]), store)
            if knowledge is None and (board.get("knowledge") or {}).get("items"):
                knowledge = board
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"pages": pages, "knowledge": knowledge}, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted(pages), len(((knowledge or {}).get("knowledge") or {}).get("items", ())),
          sorted((str(path.relative_to(TARGET)), path.stat().st_size)
                 for path in TARGET.rglob("*") if path.is_file()))


if __name__ == "__main__":
    main()
