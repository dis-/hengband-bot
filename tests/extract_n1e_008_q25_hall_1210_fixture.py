"""Freeze n1-e life-008's Quest 25 boards from the floor's first decision to the death in the hall.

Source: n1-e life-008 (Zombie Magic-Eater CL40, max HP 716) on hengband.net, Quest 25 taken
2026-12-10 11:32:59 (turn 3257063), entered 11:33:21 (turn 3300335), died 11:33:51 (turn 3305739,
capture 20261210-113356-exit-no-marker).  Copied to
C:/hengband-backups/pdca/captures/n1e-008-q25-hall-1210: ``decisions-203000-203812.jsonl.gz`` (the rows
of ~/hengbot-soak/n1-e/life-008/jsonlog/bot-decisions.jsonl{.1,} for decisions 203000-203812, one
process), ``snapshots-3256000-3305739.jsonl.gz`` (the ``player_turn`` boards of turns 3256000-3305739 of
jsonlog/snapshots/snapshots-current.jsonl.gz; none of the life's 40 snapshot files holds a ``knowledge``
row, so there is no ``skill_exp`` row to keep) and ``capture/quest-attempts.jsonl``.  Boards are matched to decisions by turn as
tests/extract_n1c_223_q25_restock_1127_fixture.py matches them; the cut is the quest's first decision
(203496) through the last (203812).

The life's logs keep no magic-eater device list (the bA/bB/bC screens are not in the boards, the
snapshots' ``power_list`` rows are the racial list only), so the fixture has none.

``home`` (S5, the optional carry of the 啓蒙の薬): the Home's first page as the board showed it
before the visit's take (turn 3256835, store_type 7, 52 of the 135 rows) and the town decisions
203409-203442 (reason and key: the shortage's take of 経験値復活の薬 at shelf index 4, then the
quest's request).

Only this extraction tool reads the capture; the committed test reads the fixture alone.

    python tests/extract_n1e_008_q25_hall_1210_fixture.py [capture-dir]
"""

from __future__ import annotations

import collections
import gzip
import json
import sys
from dataclasses import asdict
from pathlib import Path

from hengbot.monrace_knowledge import find_monrace_definitions, load_monrace_knowledge

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/hengband-backups/pdca/captures/n1e-008-q25-hall-1210")
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-008-q25-hall-1210.json.gz"
QUEST = 25


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    decisions = [row for row in _rows(ROOT / "decisions-203000-203812.jsonl.gz")
                 if (row.get("floor") or {}).get("quest_id") == QUEST]
    sequences = [row["decision_sequence"] for row in decisions]
    assert sequences == list(range(sequences[0], sequences[0] + len(sequences))), sequences[:3]
    snapshots = list(_rows(ROOT / "snapshots-3256000-3305739.jsonl.gz"))
    by_turn = collections.defaultdict(list)
    for row in snapshots:
        if row.get("type") == "player_turn":
            by_turn[row["turn"]].append(row)
    need = collections.Counter(row["turn"] for row in decisions)
    used = collections.Counter()
    boards, recorded = [], []
    for row in decisions:
        same = by_turn[row["turn"]]
        board = same[len(same) - need[row["turn"]] + used[row["turn"]]]
        used[row["turn"]] += 1
        position = row["position"]
        assert (board["player"]["y"], board["player"]["x"]) == (position["y"], position["x"]), row
        boards.append(dict(board, messages=row["messages"]))
        recorded.append({"sequence": row["decision_sequence"], "turn": row["turn"],
                         "reason": row["reason"], "key": row["key"],
                         "visible_hostiles": row.get("visible_hostiles")})
    races = load_monrace_knowledge(find_monrace_definitions(Path(__file__), None))
    ids = {monster["race_id"] for board in boards
           for field in ("visible_monsters", "detected_monsters") for monster in board.get(field, [])}
    attempts = [json.loads(line) for line in
                (ROOT / "capture" / "quest-attempts.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()]
    store = next(row for row in snapshots
                 if row.get("type") == "store" and row["turn"] == 3256835 and row.get("store"))
    town = [{"sequence": row["decision_sequence"], "reason": row["reason"], "key": row["key"]}
            for row in _rows(ROOT / "decisions-203000-203812.jsonl.gz")
            if 203409 <= row["decision_sequence"] <= 203442 and not row["reason"].endswith(":approach")]
    home = dict(turn=store["turn"], store=store["store"], inventory=store["inventory"], decisions=town)
    case = dict(source="n1e-008-q25-hall-1210", second=dict(boards=boards, recorded=recorded), home=home,
                monraces={key: asdict(races[key]) for key in sorted(ids) if key in races},
                attempts=[row for row in attempts if row.get("quest") == QUEST][-2:])
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(case, stream, ensure_ascii=False, default=sorted, separators=(",", ":"))
    sys.stdout.write(f"{OUTPUT} {OUTPUT.stat().st_size} {len(boards)} "
                     f"{recorded[0]['sequence']}-{recorded[-1]['sequence']}\n")


if __name__ == "__main__":
    main()
