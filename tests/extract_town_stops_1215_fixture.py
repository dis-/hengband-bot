"""Extract tests/fixtures/town-stops-1215-<stop>/ (tests/test_town_stops_1215_recorded.py).

Sources: the viewing server's stop captures of 2026-12-15, copied read-only to the coordinator's
scratchpad ``stops-1215/``:

* ``recall`` -- ``20261215-042237-town-blocked-survival-recall-departure-ready``: n1-c life-239
  (Zombie Magic-Eater Lv42), town:blocked:survival:recall_departure_ready at 04:22:35.
* ``rebuy`` -- ``20261215-052537-town-blocked-overweight-surplus-rebuy-loop``: n1-a life-547
  (Amberite Chaos Warrior Lv33), town:blocked:overweight-surplus-rebuy-loop at 05:25:32.
* ``town-stops-1217-batch-take`` -- ``C:/hengband-backups/captures-n1a-550-1216/
  20261217-011223-town-blocked-overweight-surplus-rebuy-loop``: n1-a life-550,
  town:blocked:overweight-surplus-rebuy-loop at 01:12:18 (tests/test_n1a_550_batch_take_1217_recorded.py).

Kept: every response line of ``state.jsonl.gz`` (``responses.json.xz``), every decision's
sequence, turn, key and reason (``decisions.json.xz``), and ``extra.json.xz``: the stdout's last
lines and, when the checkpoint has one, the Magic-Eater staff record (absorbed counts, stage).

    python tests/extract_town_stops_1215_fixture.py <stop> <capture directory> [<stop> <capture directory>]
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURES = Path(__file__).with_name("fixtures")
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(path: Path) -> list[str]:
    return [line for line in gzip.decompress(path.read_bytes()).decode("utf-8").splitlines()
            if line.strip()]


def main():
    for index in range(1, len(sys.argv) - 1, 2):
        extract(sys.argv[index], Path(sys.argv[index + 1]))


def extract(stop: str, capture: Path):
    # A later stop names its own directory (``town-stops-1217-batch-take``).
    target = FIXTURES / (stop if stop.startswith("town-stops-") else f"town-stops-1215-{stop}")
    responses = [json.loads(line) for line in _lines(capture / "state.jsonl.gz")]
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
                  "reason": row["reason"]}
                 for row in map(json.loads, _lines(capture / "bot-decisions.jsonl.gz"))
                 if "objective" in row]
    state = json.loads(gzip.decompress((capture / "policy-state.json.gz").read_bytes()))
    record = state.get("state", state).get("_me_staff_sequence") or {}
    extra = {"stdout_tail": (capture / "bot-stdout.log").read_text(encoding="utf-8").splitlines()[-4:]}
    if record:
        extra["staff"] = {"absorbed": record["absorbed"], "stage": record["stage"]}
    target.mkdir(parents=True, exist_ok=True)
    for name, data in (("responses.json.xz", responses), ("decisions.json.xz", decisions),
                       ("extra.json.xz", extra)):
        (target / name).write_bytes(lzma.compress(
            json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(len(responses), len(decisions),
          sorted((path.name, path.stat().st_size) for path in target.iterdir()))


if __name__ == "__main__":
    main()
