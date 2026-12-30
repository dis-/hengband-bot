"""Build tests/fixtures/finale-heals-out-n1e-035-1231.jsonl.gz (three windows of n1-e life-035's
Angband 100F, 2026-12-31 04:12-04:15, the death with no healing potion left) and
finale-heals-out-n1e-035-1231-lists.json.gz (its device lists at the death).

Source: C:/hengband-backups/state-logs/n1e-035-finale-death-20261231/record.gz, one JSON row a line
behind a tag letter: ``S`` the lines of the life's state.jsonl on that floor, ``D`` its decision
rows, ``F`` its finale-fights rows, ``P`` the death capture's policy-state.json (its
``_me_device_lists`` are the lists).  Each board keeps only the fields that differ from the
previous one and names the rest in ``_same`` (tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1e_035_heals_out_1231_fixture.py <record.gz>
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = "finale-heals-out-n1e-035-1231.jsonl.gz"
LISTS = "finale-heals-out-n1e-035-1231-lists.json.gz"
WINDOWS = ((7053640, 7053665), (7055317, 7055331), (7055728, 7055775))


def main(source: str) -> None:
    rows, lists = [], None
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            tag, row = line[0], json.loads(line[1:])
            if tag == "P":
                lists = row["state"]["_me_device_lists"]
            elif (tag == "S" and row.get("type") == "player_turn"
                  and any(first <= row["turn"] <= last for first, last in WINDOWS)):
                rows.append(row)
    previous = None
    with gzip.open(FIXTURES / OUT, "wt", encoding="utf-8") as stream:
        for row in rows:
            same = [key for key in row if previous is not None and key in previous
                    and previous[key] == row[key] and key not in ("type", "turn")]
            written = {key: value for key, value in row.items() if key not in same}
            if same:
                written["_same"] = same
            stream.write(json.dumps(written, ensure_ascii=False, separators=(",", ":")) + "\n")
            previous = row
    with gzip.open(FIXTURES / LISTS, "wt", encoding="utf-8") as stream:
        json.dump(lists, stream, ensure_ascii=False, separators=(",", ":"))
    print(len(rows), [sum(first <= row["turn"] <= last for row in rows) for first, last in WINDOWS])


if __name__ == "__main__":
    main(sys.argv[1])
