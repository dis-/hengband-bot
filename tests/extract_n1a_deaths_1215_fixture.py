"""Extract tests/fixtures/n1a-deaths-1215-<case>/ (tests/test_n1a_deaths_1215_recorded.py).

Sources: the viewing server's captures of n1-a on 2026-12-15, copied read-only to the
implementer's scratchpad:

* ``death547`` -- ``life-547/captures/20261215-141227-keep-running``: life-547 (Amberite Chaos
  Warrior Lv35) killed on Angband 47F at 14:12:27 by 忍耐強きもの『イブ=ツトゥル』's breaths.
* ``town548`` -- ``life-548/captures/20261215-141247-town-blocked-survival-recall-departure-
  ready``: life-548's first town visit (Lv1), town:blocked:survival:recall_departure_ready.
* ``swarm548`` -- ``life-548/captures/20261215-141319-observed-without-operation``: life-548
  killed on Yeek cave 1F at 14:13:19 by 蟲の大群.

Kept: every response line of ``state.jsonl.gz`` (``responses.json.xz``), every decision's
sequence, turn, key and reason (``decisions.json.xz``) and the stdout's last lines
(``extra.json.xz``).

    python tests/extract_n1a_deaths_1215_fixture.py <case> <capture directory> [<case> <dir>]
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


def extract(case: str, capture: Path):
    target = FIXTURES / f"n1a-deaths-1215-{case}"
    responses = [json.loads(line) for line in _lines(capture / "state.jsonl.gz")]
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
                  "reason": row["reason"]}
                 for row in map(json.loads, _lines(capture / "bot-decisions.jsonl.gz"))
                 if "objective" in row]
    extra = {"stdout_tail": (capture / "bot-stdout.log").read_text(encoding="utf-8").splitlines()[-4:]}
    target.mkdir(parents=True, exist_ok=True)
    for name, data in (("responses.json.xz", responses), ("decisions.json.xz", decisions),
                       ("extra.json.xz", extra)):
        (target / name).write_bytes(lzma.compress(
            json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(case, len(responses), len(decisions),
          sorted((path.name, path.stat().st_size) for path in target.iterdir()))


if __name__ == "__main__":
    main()
