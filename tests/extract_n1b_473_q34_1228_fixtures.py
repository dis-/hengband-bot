"""Extract tests/fixtures/n1b-473-q34-1228/ and n1b-474-q34-1228/ (tests/test_n1b_473_q34_1228_recorded.py).

Source: the incident captures of n1-b lives 473 and 474 (Amberite Warrior-Mage, build bot-049d74a7d,
2026-12-28 21:03-21:04), copied read-only from the viewing server.  Kept of each: the birth visit's
checkpoint, journal and sidecars, and ``floor.jsonl``, the recorded boards of Q34 from the snapshot ring.

    python tests/extract_n1b_473_q34_1228_fixtures.py
"""
import tests  # noqa: F401 -- the test directories on the path

import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path("C:/hengband-backups/pdca/captures/n1b-q34-start-churn-1228")
CAPTURES = {"473": "20261228-210406-livelock-exhausted", "474": "20261228-210444-player-death"}
FIXTURES = Path(__file__).with_name("fixtures")
QUEST = 34


def main() -> None:
    for life, name in CAPTURES.items():
        capture = SOURCE / f"life-{life}" / "incident-captures" / name
        target = FIXTURES / f"n1b-{life}-q34-1228"
        extract(capture / "town-arrival", target, 10_000, frozenset({"_loadout_report_path"}))
        with gzip.open(capture / "snapshots/snapshots-current.jsonl.gz", "rt", encoding="utf-8") as stream:
            lines = [line.strip() for line in stream if line.strip()]
        kept = [line for line in lines
                if (row := json.loads(line)).get("type") == "player_turn"
                and (row.get("floor") or {}).get("quest_id") == QUEST]
        (target / "floor.jsonl.xz").write_bytes(
            lzma.compress(("\n".join(kept) + "\n").encode("utf-8"), preset=PRESET))
        print(life, len(kept), json.loads(kept[-1])["turn"],
              {path.name: path.stat().st_size for path in target.iterdir()})


if __name__ == "__main__":
    main()
