"""Extract tests/fixtures/loop-false-positives-1129/ (tests/test_loop_false_positives_1129_recorded.py).

Source: read-only copies in C:/hengband-backups/pdca/captures/loop-false-positives-1129/, one
directory a stop, both loop-detected on bot main d0b1d7c5f (2026-11-29):

  n1c-225/  n1-c life-225 (zombie Magic-Eater CL39, Angband 69F), stop 04:58:24 (turn 4105168):
  n1b-423/  n1-b life-423 (Klackon Magic-Eater CL29, Angband 29F), stop 03:56:48 (turn 3803548):

    boards.jsonl.gz  the player-turn boards of the incident capture's ``snapshots-current.jsonl.gz``
                     (incident-captures/<stop>/snapshots, the gzip members decoded from the first
                     whole one)
    live.json        [turn, reason, key, decision sequence] of the life's decision logs
                     (jsonlog/bot-decisions.jsonl* and the capture's town-arrival/decisions.jsonl)
                     around the floor visit
    me-lists.json    the absorbed-power lists (``_me_device_lists``) of the capture's
                     town-arrival/policy.pkl (the snapshot log does not carry them)

Kept: from the stop floor's arrival (n1-c 4101001, n1-b 3798493) to the stop, the first board of
every game turn the bot decided on, the live decisions of those turns, and the lists.

    python tests/extract_loop_false_positives_1129_fixtures.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET

ROOT = Path("C:/hengband-backups/pdca/captures/loop-false-positives-1129")
FIXTURE = Path(__file__).with_name("fixtures") / "loop-false-positives-1129"
# (source directory, the stop floor's arrival turn, the stop turn)
CASES = {"n1c-225": (4101001, 4105168), "n1b-423": (3798493, 3803548)}


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=PRESET))


def main():
    for name, (first, last) in CASES.items():
        source, target = ROOT / name, FIXTURE / name
        target.mkdir(parents=True, exist_ok=True)
        live = [row for row in json.loads((source / "live.json").read_text(encoding="utf-8"))
                if first <= row[0] <= last]
        decided = {row[0] for row in live}
        boards, seen = [], set()
        with gzip.open(source / "boards.jsonl.gz", "rt", encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                turn = json.loads(line)["turn"]
                if turn in decided and turn not in seen:
                    seen.add(turn)
                    boards.append(line.strip())
        _xz(target / "boards.jsonl.xz", "\n".join(boards) + "\n")
        _xz(target / "live-decisions.json.xz", json.dumps(live, ensure_ascii=False))
        _xz(target / "me-device-lists.json.xz", (source / "me-lists.json").read_text(encoding="utf-8"))
    print(sorted((str(path.relative_to(FIXTURE)), path.stat().st_size)
                 for path in FIXTURE.rglob("*") if path.is_file()))


if __name__ == "__main__":
    main()
