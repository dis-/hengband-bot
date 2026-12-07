"""Extract tests/fixtures/n1a-546-homefull-destroy-1207/ (tests/test_n1a_546_homefull_destroy_1207_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-cc63d7620), the 2026-12-07 14:38:30 stop
``store-settled`` (turn 14961918, stuck prompt 「本当に2冊の Lv1 仙術の魔法書[入門書] {@ma!k}ですか?
[y/n]」), the incident capture's state.jsonl.gz
(``jsonlog/incidents-n1a-546-143830/20261207-143830-store-settled``, read-only).  The capture holds
no town-arrival checkpoint.  Kept (``boards.json.xz``), by the row of state.jsonl.gz:

* ``dungeon``: row 25, the last dungeon board (Angband 45F, recalling, turn 14961729);
* ``arrival``: row 26, the first town board (turn 14961731);
* ``overweight``: row 44, the board of decision 964 (turn 14961838), the first
  town:overweight-surplus-destroyed:home-full (``01kf``, a ration destroyed);
* ``stop``: row 60, the board of decision 976 (turn 14961918), ``01ka`` (the stuck prompt);
* ``knowledge``: row 38, the ``~9`` Home list of 240 rows (turn 14961835);
* ``pages``: the first page (page_top 0) each store showed in the rows, by store type (the Home
  240/240 at row 30, the Magic shop rows 34-36 and 48, the Bookstore row 58).

    python tests/extract_n1a_546_homefull_destroy_1207_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband/bot-client/jsonlog/incidents-n1a-546-143830/"
              "20261207-143830-store-settled/state.jsonl.gz")
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-homefull-destroy-1207"
ROWS = {"dungeon": 25, "arrival": 26, "overweight": 44, "stop": 60, "knowledge": 38}
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    with gzip.open(SOURCE, "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    kept = {name: rows[index] for name, index in ROWS.items()}
    pages = {}
    for row in rows:
        store = row.get("store")
        if store and not store.get("page_top"):
            pages[str(store["store_type"])] = store
    kept["pages"] = pages
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(kept, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted(pages), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
