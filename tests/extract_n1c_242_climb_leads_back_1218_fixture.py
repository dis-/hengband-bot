"""Extract the n1-c life-242 boards of 2026-12-18 01:27:06-01:27:47 (Angband 71F <-> 70F, the
loop) for tests/test_n1c_242_climb_leads_back_1218_recorded.py.

    python tests/extract_n1c_242_climb_leads_back_1218_fixture.py \
        C:/hengband-backups/state-logs/n1c-242-loop-20261218-0127/20261218-012747-loop-detected

(the directory of capture.tgz unpacked).  Writes tests/fixtures/n1c-242-climb-leads-back-1218/
boards.json.xz: the capture's player-turn boards (state.jsonl, as the game sent them), the live
decisions (bot-decisions.jsonl: time, sequence, turn, reason, key, floor level), the capture's
absorption record (policy-state.json ``_me_staff_sequence.absorbed``) and the over-extension
ceiling the decisions report (bot-decisions.jsonl ``over_extension.angband_overextend_ceiling``,
cli.py: policy ``_overextend_ceiling``; the policy-state capture does not carry it)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1c-242-climb-leads-back-1218" / "boards.json.xz"


def main(capture: Path) -> None:
    boards = []
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            raw = json.loads(line)
            if raw.get("type") == "player_turn":
                boards.append(raw)
    decisions = []
    ceilings = set()
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            decisions.append({key: row.get(key) for key in
                              ("time", "decision_sequence", "turn", "reason", "key")}
                             | {"level": (row.get("floor") or {}).get("level")})
            ceilings.add((row.get("over_extension") or {}).get("angband_overextend_ceiling"))
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as handle:
        absorbed = json.load(handle)["state"]["_me_staff_sequence"]["absorbed"]
    (ceiling,) = ceilings
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(
        {"boards": boards, "decisions": decisions, "absorbed": absorbed,
         "overextend_ceiling": ceiling},
        ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", boards[0]["turn"], boards[-1]["turn"])
    print(len(decisions), "decisions, ceiling", ceiling)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
