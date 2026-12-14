"""Extract the n1-a life-547 patron-genocide stop screen (2026-12-14 20:52:24).

Usage: extract_n1a_547_patron_genocide_1214_fixture.py <capture-dir>

The capture's control-at-stop.json.gz holds the screen the server served at
the stop: the symbol-genocide prompt of the Chaos Warrior's patron reward at
row zero with its published input context (command_char).  Only the screen is
kept; the tests build their own operations around it.
"""

import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-547-patron-genocide-1214" / "screen-at-stop.json"


def main(capture: Path) -> None:
    with gzip.open(capture / "control-at-stop.json.gz", "rt", encoding="utf-8") as stream:
        stop = json.load(stream)
    screen = stop["screen"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"time": stop.get("time"), "screen": screen},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(OUT, screen["lines"][0].rstrip(), screen.get("input_context"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
