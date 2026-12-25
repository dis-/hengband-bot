"""Freeze n1-e life-027's last Quest 33: the Healing gone, a teleport on every 即死 board to the death.

Source: n1-e life-027 (Zombie Magic-Eater CL46, max HP 939) died on the quest floor [0,45,33] at
2026-12-26 00:38 (turn 6054566 the last board).  Copied from the server to
C:/hengband-backups/pdca/n1e-027-q33-sweep-teleport-death-1226/:

 * ``jsonlog/snapshots/*.jsonl.gz``: every board of the quest;
 * ``jsonlog/bot-decisions.jsonl``: the decisions (reason and key kept, by turn);
 * ``captures/20261226-003835-exit-no-marker/policy-state.json.gz``: the quest navigator and the
   absorbed-device lists the policy held at the death.

Only this tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1e_027_q33_healing_gone_leave_1226_fixture.py [copies-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

COPIES = Path("C:/hengband-backups/pdca/n1e-027-q33-sweep-teleport-death-1226")
SNAPSHOTS = ("snapshots-20261226-003549-f857fb.jsonl.gz", "snapshots-current.jsonl.gz")
CAPTURE = "20261226-003835-exit-no-marker"
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-027-q33-healing-gone-leave-1226"
QUEST = 33
# The last teleport with a Healing left, the last Healing drunk, the first 即死 board with none, the
# quiet landing after it; then a summon received on an 即死 board and the HP 411 board of the end.
BOARDS = (6053427, 6053436, 6053443, 6053452, 6054283, 6054483)
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(stream):
    try:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    except EOFError:
        return


def main():
    copies = Path(sys.argv[1]) if len(sys.argv) > 1 else COPIES
    boards = {}
    for name in SNAPSHOTS:
        with gzip.open(copies / "jsonlog" / "snapshots" / name, "rt", encoding="utf-8",
                       errors="surrogateescape") as stream:
            for raw in _rows(stream):
                if (raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST
                        and raw["turn"] in BOARDS and raw["turn"] not in boards):
                    boards[raw["turn"]] = raw
    with open(copies / "jsonlog" / "bot-decisions.jsonl", encoding="utf-8", errors="replace") as stream:
        decisions = [{"turn": row["turn"], "reason": row["reason"], "key": row["key"]}
                     for row in _rows(stream)
                     if row.get("turn", 0) >= BOARDS[0] and "reason" in row and "key" in row]
    with gzip.open(copies / "captures" / CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    case = {"source": copies.name, "boards": [boards[turn] for turn in BOARDS], "decisions": decisions,
            "navigator": state["quest_navigators"][str(QUEST)],
            "me_device_lists": state["state"]["_me_device_lists"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "case.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(case['boards'])} boards, {len(decisions)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
