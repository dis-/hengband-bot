"""Extract tests/fixtures/lease-depth-progress-1130/ (tests/test_lease_depth_progress_1130_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater CL34), read-only copies of the viewing server's files in
C:/hengband-backups/pdca/captures/lease-depth-progress-1130/ (copied 2026-11-30 from
~/hengbot-soak/n1-b/life-424/jsonlog/):

  snapshots-20261130-150754-09cfbe.jsonl.gz  \\  the five Angband 30F dives of 14:55-15:19
  snapshots-20261130-152153-0a91cd.jsonl.gz  /   (turns 5097891-5156463), no resist_chaos worn
  posted-characters-1455-1519.jsonl.gz        bot-posted-characters.jsonl 14:55:54-15:19:13: five
                                              town:recall-to-angband reads, then 15:19:13
                                              town:recall-to-alt-dungeon (the Orc cave lease)
  20261130-220219.726649572-turn5687118/      the town-arrival checkpoint of 22:02 (after an Orc
                                              cave 23F dive; lease 40, 19 dives, resist_chaos worn)
  alternate-dungeon-2218.json                 the live record at 22:18 (lease 40, dives 20)

Kept: the checkpoint and its journal row 0 (the arrival board); the floor boards of the five dives
(``boards.jsonl.xz``: of each floor segment from the town stay before the first dive to the town
arrival after the fifth, its first and last player-turn board; of the last, its first board only);
the decisions of the posted window whose reasons read or wait for a Recall or escape
(``decisions.json.xz``: time, sequence, reason).

    PYTHONPATH="src;tests" python tests/extract_lease_depth_progress_1130_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path("C:/hengband-backups/pdca/captures/lease-depth-progress-1130")
VISIT = SOURCE / "20261130-220219.726649572-turn5687118"
SNAPSHOTS = ("snapshots-20261130-150754-09cfbe.jsonl.gz", "snapshots-20261130-152153-0a91cd.jsonl.gz")
POSTED = SOURCE / "posted-characters-1455-1519.jsonl.gz"
TARGET = Path(__file__).with_name("fixtures") / "lease-depth-progress-1130"
FIRST_TURN = 5096764   # the town stay before the first Angband 30F dive
LAST_TURN = 5156532    # the town arrival after the fifth
WORDS = ("recall", "return", "emergency", "teleport", "escape")


def _segments():
    segments = []
    for name in SNAPSHOTS:
        with gzip.open(SOURCE / name, "rt", encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue  # the log's last line may be cut
                if row.get("type") != "player_turn" or not FIRST_TURN <= row["turn"] <= LAST_TURN:
                    continue
                floor = row["floor"]
                key = (floor["dungeon_id"], floor["level"])
                if not segments or segments[-1][0] != key:
                    segments.append([key, row, row])
                segments[-1][2] = row
    return segments


def main() -> None:
    extract(VISIT, TARGET, 1, frozenset({"_loadout_report_path"}))
    boards = []
    segments = _segments()
    for index, (_key, first, last) in enumerate(segments):
        boards.append(first)
        if index < len(segments) - 1 and last is not first:
            boards.append(last)
    (TARGET / "boards.jsonl.xz").write_bytes(lzma.compress(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in boards).encode("utf-8"),
        preset=PRESET))
    decisions, previous = [], None
    with gzip.open(POSTED, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            decision = row["decision"]
            if decision["sequence"] == previous:
                continue
            previous = decision["sequence"]
            if any(word in decision["reason"] for word in WORDS):
                decisions.append([row["time"], decision["sequence"], decision["reason"]])
    (TARGET / "decisions.json.xz").write_bytes(lzma.compress(
        json.dumps(decisions, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))
    print([(row["turn"], row["floor"]["dungeon_id"], row["floor"]["level"]) for row in boards])


if __name__ == "__main__":
    main()
