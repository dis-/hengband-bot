"""Extract tests/fixtures/n1e-022-guardian-tier-recursion-1220.json.xz
(tests/test_n1e_022_guardian_tier_recursion_1220_recorded.py).

Source (copied read-only from the viewing server to
C:/hengband-backups/state-logs/n1e-022-recursion-20261220/n1e022.tgz, unpacked beside it):
n1-e life-022 (Magic-Eater Lv37, build bot-61541a65d), the server's stop capture
20261220-230310-exit-no-marker (Dark cave 49F, 2026-12-20 23:03:08, the bot process died with
RecursionError): its ``state.jsonl.gz`` (the boards before the stop) and ``bot-decisions.jsonl.gz``
(their decisions).  The last ``KEPT`` player-turn boards are kept, with the decisions of their turns.

    python tests/extract_n1e_022_guardian_tier_recursion_1220_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1e-022-recursion-20261220/captures/"
               "20261220-230310-exit-no-marker")
TARGET = Path(__file__).with_name("fixtures") / "n1e-022-guardian-tier-recursion-1220.json.xz"
KEPT = 12


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    boards = [row for row in _lines(CAPTURE / "state.jsonl.gz")
              if row.get("type") == "player_turn"][-KEPT:]
    turns = {row["turn"] for row in boards}
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
                  "reason": row["reason"]}
                 for row in _lines(CAPTURE / "bot-decisions.jsonl.gz") if row["turn"] in turns]
    TARGET.write_bytes(lzma.compress(json.dumps(
        {"source": CAPTURE.name, "boards": boards, "decisions": decisions},
        ensure_ascii=False).encode("utf-8"), preset=9 | lzma.PRESET_EXTREME))
    print(TARGET.name, TARGET.stat().st_size, len(boards), len(decisions))


if __name__ == "__main__":
    main()
