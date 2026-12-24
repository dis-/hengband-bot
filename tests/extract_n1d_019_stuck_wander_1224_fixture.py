"""Extract tests/fixtures/n1d-019-stuck-wander-1224/ (tests/test_n1d_019_stuck_wander_1224_recorded.py).

Sources (copied read-only from the viewing server to
C:/hengband-backups/pdca/n1d-019-stuck-wander-1224/): n1-d life-019 (Magic-Eater Lv46, build
bot-ab2f8ff8a), stopped 2026-12-24 00:23:07 on Angband 94F (turn 4718019).

* ``20261224-002304-loop-detected/`` -- the incident capture: ``town-arrival/`` (the policy
  checkpoint of the 00:17 town arrival and its 30 journalled rows) and ``snapshots/`` (the boards).
* ``floor.jsonl.gz`` -- the floor visit's 1,625 decisions 99807-101431 (bot-decisions.jsonl: key,
  reason) joined one to one to the snapshot file's boards.  One board is missing in the snapshot
  file (decision 100015, loot:identify-floor-item, turn 4712755).
* ``ck-<sequence>.pkl`` -- the policy before decision <sequence>: the town arrival's checkpoint,
  its 30 rows and the floor's boards replayed on main ab2f8ff8ac, the recorded key acknowledged on
  every board.

DECLARED RECONSTRUCTED: the snapshot file is written by the game, so its boards lack the
executor's completion marks (input_executor ``_completed_operation_owner`` / ``_receipt``).  They
are put back from the previous decision: on all 6,505 journalled 50F+ boards of the comparison
corpus the owner is the previous decision's reason, and a Magic-Eater refusal is the game's
「呪文をうまく唱えられなかった！」.  The replay to the two checkpoints also put back, where the record
shows it: the Magic-Eater menu list after each absorbed use (the rows last held), the absorbed Rod
of Detection's charge (ready on the boards the record casts Detect All, recharging on the others),
and the explore window and the use note of a decision the replay chose otherwise (15 and 1 of
1,624 decisions; 105 answers differed, none in 101149-101431).

    python tests/extract_n1d_019_stuck_wander_1224_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/n1d-019-stuck-wander-1224")
TARGET = Path(__file__).with_name("fixtures") / "n1d-019-stuck-wander-1224"
PRESET = 9 | lzma.PRESET_EXTREME
FAILED_CAST = "呪文をうまく唱えられなかった！"
# (first, last) decision of each window kept, with the checkpoint before its first one.
WINDOWS = {"escape": (101089, 101151), "breakout": (101381, 101431)}


def _write(name, data: bytes):
    path = TARGET / name
    path.write_bytes(lzma.compress(data, preset=PRESET))
    print(name, path.stat().st_size)


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def marked(row, previous):
    """The row's board with the previous decision's completion marks (module docstring)."""
    board = json.loads(row["inputs"][-1])
    said = [text for line in row["inputs"] for text in json.loads(line).get("messages", ())]
    failed = FAILED_CAST in said and (previous["key"] or " ")[0] in "mU"
    board["_completed_operation_owner"] = previous["reason"]
    board["_completed_operation_receipt"] = {
        "owner": previous["reason"], "refusal": "failed:magic-eater" if failed else None,
        "accepted_segments": [], "terminal_kind": "command"}
    return board


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    kept = {}
    with gzip.open(ROOT / "floor.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["seq"] >= min(first for first, _last in WINDOWS.values()) - 1:
                kept[row["seq"]] = row
    sources = {"floor.jsonl.gz": _sha256(ROOT / "floor.jsonl.gz")}
    for name, (first, last) in WINDOWS.items():
        checkpoint = ROOT / f"ck-{first}.pkl"
        sources[checkpoint.name] = _sha256(checkpoint)
        _write(f"{name}-policy.pkl.xz", checkpoint.read_bytes())
        _write(f"{name}.json.xz", json.dumps(
            [{"sequence": sequence, "key": kept[sequence]["key"],
              "reason": kept[sequence]["reason"],
              "board": marked(kept[sequence], kept[sequence - 1])}
             for sequence in range(first, last + 1)], ensure_ascii=False).encode("utf-8"))
    (TARGET / "source.json").write_text(json.dumps(
        {"root": ROOT.as_posix(), "sha256": sources}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
