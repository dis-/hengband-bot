"""Extract tests/fixtures/proven-stops-1230/ (tests/test_proven_stops_1230_recorded.py).

Source: SOURCE holds the first boards of the two volleys with the decisions taken on them, cut by turn
from the lives' jsonlog/snapshots and bot-decisions.jsonl on the viewing server, and the last
``spell_list`` record of each stop's capture (n1-b life-476 Yeek cave 1F, n1-a life-550 Orc cave 21F,
2026-12-30 22:00-22:31).

    python tests/extract_proven_stops_1230_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband-backups/pdca/realm-spell-volley-stall-1230")
FIXTURE = Path(__file__).with_name("fixtures") / "proven-stops-1230"
CAPTURES = {"B": "20261230-223115-stall-ranged-realm-spell-zap",
            "A": "20261230-220114-stall-ranged-realm-spell-magic-missile"}
BOARDS = 24


def _lines(path: Path):
    return map(json.loads, gzip.decompress(path.read_bytes()).decode("utf-8").splitlines())


def main():
    cases = {case: {"boards": [], "decisions": []} for case in CAPTURES}
    for row in _lines(SOURCE / "boards.jsonl.gz"):
        if row["case"] not in cases:
            continue
        for kind in ("board", "decision"):
            if kind in row:
                cases[row["case"]][kind + "s"].append(row[kind])
    for case, capture in CAPTURES.items():
        kept = cases[case]
        first = kept["decisions"][0]["turn"]
        kept["boards"] = [board for board in kept["boards"] if board["turn"] >= first][:BOARDS]
        last = kept["boards"][-1]["turn"]
        kept["decisions"] = [each for each in kept["decisions"] if each["turn"] <= last]
        lists = [row for row in _lines(SOURCE / capture / "state.jsonl.gz")
                 if row.get("type") == "spell_list"]
        kept["spell_list"] = {name: lists[-1][name] for name in ("type", "turn", "player", "spell_list")}
        print(case, len(kept["boards"]), len(kept["decisions"]), first, last)
    FIXTURE.mkdir(parents=True, exist_ok=True)
    path = FIXTURE / "volleys.json.xz"
    path.write_bytes(lzma.compress(json.dumps(cases, ensure_ascii=False).encode("utf-8"), preset=9))
    print(path.stat().st_size)


if __name__ == "__main__":
    main()
