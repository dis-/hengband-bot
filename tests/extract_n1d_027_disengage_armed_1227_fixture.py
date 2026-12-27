"""Extract tests/fixtures/n1d-027-disengage-armed-1227/ (test_n1d_027_disengage_armed_1227_recorded.py).

Source: n1-d life-027 (Zombie Magic-Eater Lv40), build bot-924bcc91c, 2026-12-27 19:14:38, dungeon 14
47F: the stop ``stuck-prompt:combat:disengage-armed``.  Read-only copies of the incident capture's
``town-arrival/`` (19:13:02, turn 4977715) and of the soak capture (``state.jsonl.gz``,
``bot-decisions.jsonl.gz``) in C:/hengband-backups/pdca/disengage-armed-reason-1227/.

Kept: the arrival policy with every copied sidecar and one journal row, the last ``LINES`` response
lines before the stop (boards and the power lists between them), the decisions' key and reason and the
absorbed device lists the live policy held at the stop (the incident capture's ``policy-state.json``,
``_me_device_lists``: flight_recorder keeps them for this).

    PYTHONPATH=.;src;tests python tests/extract_n1d_027_disengage_armed_1227_fixture.py <visit dir> <capture dir> <policy-state.json>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

import tests  # noqa: F401 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract

NAME = "n1d-027-disengage-armed-1227"
LINES = 50


def _held(node, name):
    """The value of ``name`` anywhere in the nested saved state."""
    if isinstance(node, dict):
        if name in node:
            return node[name]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _held(child, name)
            if found is not None:
                return found
    return None


def main() -> None:
    visit, capture, state = map(Path, sys.argv[1:4])
    fixture = Path(__file__).with_name("fixtures") / NAME
    extract(visit, fixture, 1)
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        lines = [line for line in stream if line.strip()][-LINES:]
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [row for row in map(json.loads, stream) if "objective" in row]
    rows = [{name: row[name] for name in ("decision_sequence", "turn", "key", "reason")}
            for row in rows]
    lists = _held(json.loads(state.read_text(encoding="utf-8")), "_me_device_lists")
    (fixture / "fight.json.xz").write_bytes(lzma.compress(json.dumps(
        {"lines": lines, "decisions": rows, "device_lists": lists}, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
