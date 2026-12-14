"""Extract tests/fixtures/n1c-238-town-death-1214/ (tests/test_n1c_238_town_death_1214.py).

Source: n1-c life-238 (Zombie Magic-Eater, quick-start template, build bot-a5b8789e3), the viewing
server's stop capture of 2026-12-14 16:51:32 (the death in town at turn 89671), copied read-only to
the coordinator's scratchpad ``n1c-238-town-death-165132/``.  ``state.jsonl.gz`` holds the last
171 response lines (the character dump and 170 boards, turn 86846-89671: Quest 1, the stair out,
the town); ``n1c238-dec.jsonl.gz`` every decision of the life (0-1070).

Kept: every response line (``responses.json.xz``) and each decision's sequence, turn, key, reason,
HP and messages (``decisions.json.xz``; the messages of decisions 700-800 are the urchin fight the
boards do not cover).

    python tests/extract_n1c_238_town_death_1214_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-238-town-death-1214"
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(path: Path) -> list[str]:
    return [line for line in gzip.decompress(path.read_bytes()).decode("utf-8").splitlines()
            if line.strip()]


def main():
    capture = Path(sys.argv[1])
    responses = [json.loads(line) for line in _lines(capture / "state.jsonl.gz")]
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
                  "reason": row["reason"], "hp": row["player"]["hp"],
                  "messages": row.get("messages") or []}
                 for row in map(json.loads, _lines(capture / "n1c238-dec.jsonl.gz"))
                 if "objective" in row]
    FIXTURE.mkdir(parents=True, exist_ok=True)
    for name, data in (("responses.json.xz", responses), ("decisions.json.xz", decisions)):
        (FIXTURE / name).write_bytes(lzma.compress(
            json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(len(responses), len(decisions),
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
