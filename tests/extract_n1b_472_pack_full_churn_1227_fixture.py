"""Extract tests/fixtures/n1b-472-pack-full-churn-1227/ (test_n1b_472_pack_full_churn_1227_recorded.py).

Source: n1-b life-472 (Warrior-Mage Lv40), build bot-f68ef7b19, 2026-12-27, copied read-only from the
server's ``~/hengbot-soak/n1-b/life-472/``:

- ``town-arrival/20261227-124813.990628956-turn13520681``: the visit of 12:48:13-12:48:21 (12
  decisions), ended by town:repetition-depart:recall with 22 of 23 stacks (``visit/``);
- ``town-arrival/20261227-125005.968796067-turn13524223``: the next visit, 12:50:05-12:51:19, up to
  the Temple of the third town of its Black Market tour (``tour/``, ``TOUR_ROWS`` rows);
- ``dive.json.xz``: of the dive between them (jsonlog/snapshots and bot-decisions.jsonl), the first
  three boards, the boards from six before the pickup that filled the pack (turn 13523902, 12:49:42)
  to the full one after it (``FULL_TURN``), and their decision rows.

``boards.json.xz``: the first page each store of the first town showed on the two visits, and the
tour's first ``~9`` Home list.

    PYTHONPATH=".;src;tests" python tests/extract_n1b_472_pack_full_churn_1227_fixture.py <town-arrival dir> <dive.json.xz>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

TARGET = Path(__file__).with_name("fixtures") / "n1b-472-pack-full-churn-1227"
VISIT = "20261227-124813.990628956-turn13520681"
TOUR = "20261227-125005.968796067-turn13524223"
VISIT_ROWS, TOUR_ROWS = 12, 84
FIRST_TOWN_ROWS = 34  # the tour's rows in the first town
HOME = 7
FULL_TURN = 13523904  # the later boards hold the recording's recall
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_purchase_source_journal_path", "_home_disposal.history_path"})


def lines(visit, count):
    with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
        for _, text in zip(range(count), stream):
            row = json.loads(text)
            yield from (json.loads(line) for line in [*row["inputs"], row["line"]] if line)


def main() -> None:
    source, dive = Path(sys.argv[1]), Path(sys.argv[2])
    TARGET.mkdir(parents=True, exist_ok=True)
    extract(source / VISIT, TARGET / "visit", VISIT_ROWS, left_out=LEFT_OUT)
    extract(source / TOUR, TARGET / "tour", TOUR_ROWS, left_out=LEFT_OUT)
    pages, knowledge = {}, None
    for visit, count in ((VISIT, VISIT_ROWS), (TOUR, FIRST_TOWN_ROWS)):
        for board in lines(source / visit, count):
            store = board.get("store")
            if store and store["store_type"] != HOME and not store.get("page_top"):
                pages.setdefault(str(store["store_type"]), store)
            if knowledge is None and (board.get("knowledge") or {}).get("items"):
                knowledge = board
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"pages": pages, "knowledge": knowledge}, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    record = json.loads(lzma.decompress(dive.read_bytes()))
    (TARGET / "dive.json.xz").write_bytes(lzma.compress(json.dumps(
        {part: [row for row in record[part] if row["turn"] <= FULL_TURN]
         for part in ("boards", "decisions")}, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted(pages), len(knowledge["knowledge"]["items"]),
          sorted((str(path.relative_to(TARGET)), path.stat().st_size)
                 for path in TARGET.rglob("*") if path.is_file()))


if __name__ == "__main__":
    main()
