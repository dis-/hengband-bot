"""Cut the fixture of tests/test_n1a_550_99f_search_churn_1229_recorded.py.

Source: copies of n1-a life-550's own records, Angband 99F 2026-12-29 (build bot-c38834aa3):
``state.jsonl`` (gzip; the boards of turns FIRST..CLOSED, and the spell list before them) and the
rotated ``bot-decisions.jsonl.N`` (gzip; turns FIRST..LAST, the fields the test reads).
Run: python tests/extract_n1a_550_99f_search_churn_1229_fixture.py <state.gz> <decisions.gz>...
"""
import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-99f-search-churn-1229"
FIELDS = ("decision_sequence", "turn", "reason", "key", "position", "pingpong")
FIRST, LAST = 25514704, 25515558  # the flash at (9,175); two rounds of the region and more after it
CLOSED = 25515126  # the first round of it walked whole: the replay stops there, so no board after it


def lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        try:
            for line in stream:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue  # the copy began or ended inside a row the bot was writing
        except EOFError:
            return


def write(name, rows):
    with gzip.GzipFile(OUT / name, "wb", mtime=0) as out:
        for row in rows:
            out.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))


def main(state: str, *decisions: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    spells, boards = [], []
    for row in lines(state):
        if row.get("type") == "spell_list" and not boards:
            spells = [row]
        elif row.get("type") == "player_turn" and FIRST <= row["turn"] <= CLOSED:
            boards.append(row)
    write("state.jsonl.gz", spells + boards)
    write("decisions.jsonl.gz", (
        {name: row.get(name) for name in FIELDS} for path in decisions for row in lines(path)
        if FIRST <= (row.get("turn") or 0) <= LAST))


if __name__ == "__main__":
    main(*sys.argv[1:])
