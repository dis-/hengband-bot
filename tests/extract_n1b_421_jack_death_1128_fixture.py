"""Extract tests/fixtures/n1b-421-jack-death-1128/ (tests/test_n1b_421_jack_death_1128_recorded.py).

Source: n1-b life-421 (Klackon Magic-Eater CL36, HP 578, speed +3, killed on Angband 49F by
『影のジャック』 2026-11-28 23:26:06), read-only copies in
C:/hengband-backups/pdca/captures/n1b-421-jack-death-1128/:

  snapshots-current-decoded.jsonl.gz
                       the viewing server's live snapshot log ``snapshots-current.jsonl.gz`` of
                       the incident capture 20261128-232606-player-death (its 16 MiB tail, the
                       gzip members decoded from the first whole one): turns 5945515-5968378
  n1b-421-decisions-49f.json
                       (turn, reason, key) of ``jsonlog/bot-decisions.jsonl`` from the 49F
                       arrival (5959811) to the death board
  n1b-421-me-device-lists-5945741.json
                       the absorbed-power lists of the town-arrival checkpoint
                       20261128-232045 (policy.pkl ``_me_device_lists``, turn 5945741)
  n1b-421-turn5945741/ the town-arrival checkpoint itself (policy.pkl, journal, sidecars)
  town-360.ckpt        the policy after rows 0-359 of that visit, replayed following the live
                       keys on main 482cacd58 (latch_onset_capture.checkpoint_bytes)

Kept: the player-turn boards of the two 49F windows (A 5963540-5963701: 『影のジャック』 seen,
the scroll, the first storm and the absorbed Teleportation; B 5968200-5968378: the last storm and
the heal), the windows' live decisions and the lists; and two town fixtures
(tests/support/town_arrival_fixture): ``arrival/``, the arrival checkpoint with journal rows 0-39
(row 39 the Magic shop's page shelving a Staff of Teleportation), and ``town/``, the row-360
checkpoint as ``policy.pkl`` with journal rows 360-364 (the departure is row 364), each with the
arrival's sidecars, xz-compressed.

    python tests/extract_n1b_421_jack_death_1128_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-421-jack-death-1128")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-421-jack-death-1128"
WINDOWS = ((5963540, 5963701), (5968200, 5968378))
TOWN_FIRST, TOWN_LAST = 360, 364
ARRIVAL_ROWS = 40
TOWN_CHECKPOINT = "town-360.ckpt"


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _inside(turn):
    return any(first <= turn <= last for first, last in WINDOWS)


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    with gzip.open(ROOT / "snapshots-current-decoded.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            if (row.get("type") == "player_turn" and _inside(row["turn"])
                    and row["turn"] not in seen):
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-49f.jsonl.xz", "\n".join(boards) + "\n")
    decided = [row for row in json.loads((ROOT / "n1b-421-decisions-49f.json").read_text(encoding="utf-8"))
               if _inside(row[0])]
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(decided, ensure_ascii=False))
    _xz(FIXTURE / "me-device-lists.json.xz",
        (ROOT / "n1b-421-me-device-lists-5945741.json").read_text(encoding="utf-8"))
    visit = ROOT / "n1b-421-turn5945741"
    extract(visit, FIXTURE / "arrival", ARRIVAL_ROWS, frozenset({"_loadout_report_path"}))
    extract(visit, FIXTURE / "town", 0, frozenset({"_loadout_report_path"}))
    # The row-360 policy in the arrival checkpoint's place, and the rows from it (module docstring).
    (FIXTURE / "town" / "policy.pkl.xz").write_bytes(
        lzma.compress((ROOT / TOWN_CHECKPOINT).read_bytes(), preset=PRESET))
    journal = gzip.decompress((visit / "journal.jsonl.gz").read_bytes()).splitlines(True)
    (FIXTURE / "town" / "journal.jsonl.xz").write_bytes(
        lzma.compress(b"".join(journal[TOWN_FIRST:TOWN_LAST + 1]), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.rglob("*") if path.is_file()))


if __name__ == "__main__":
    main()
