"""Extract the n1-b life-427 Cure Light Wounds run fixture (Angband 94F, 2026-12-04).

Sources (~/hengbot-soak/n1-b/life-427/, copied read-only to
C:/hengband-backups/pdca/captures/n1b-427-cl-spam-1204/):

- floor94.jsonl.gz: the 94F visit (player turns 11929304-11930043), boards cut from the jsonlog
  snapshots (snapshots-current.jsonl.gz) and decision rows from the incident capture's
  decision-tail.jsonl (``{"kind": "board", "board": ...}`` / ``{"kind": "row", ...}``).
  Kept: 11929960 (the first esp-threat:heal 'mAq', HP 455/731), 11930005 (the step after which a
  カオス・ハウンド's breath took 114) and 11930008 (the next 'mAq', HP 537/731).
- me-lists-arrival.json: the town-arrival checkpoint's (06:15) absorbed power lists.
- 20261204-062610-loop-detected/policy-state.json.gz: the floor's me_powers memory
  (``_me_power_floor``, written at 11929869).

    python tests/extract_n1b_427_cl_spam_1204_fixture.py
"""
import gzip
import json
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-427-cl-spam-1204")
FIXTURES = Path(__file__).with_name("fixtures")
TURNS = (11929960, 11930005, 11930008)
# The me_powers uses after the memory's checkpoint (11929869), from the decision rows.
LATER_USES = (11929951, 11929957)


def main() -> None:
    boards, rows = {}, {}
    with gzip.open(ROOT / "floor94.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            if record["kind"] == "board":
                boards.setdefault(record["board"]["turn"], record["board"])
            else:
                rows.setdefault(record["turn"], []).append(record)
    with gzip.open(ROOT / "20261204-062610-loop-detected" / "policy-state.json.gz", "rt",
                   encoding="utf-8") as stream:
        memory = json.load(stream)["state"]["_me_power_floor"]
    later = []
    for turn in LATER_USES:
        row = max(rows[turn], key=lambda each: each["seq"])
        player = boards[turn]["player"]
        later.append({"turn": turn, "reason": row["reason"], "key": row["key"],
                      "position": [player["y"], player["x"]]})
    path = FIXTURES / "n1b-427-cl-spam-1204.jsonl.gz"
    with gzip.GzipFile(path, "wb", mtime=0) as out:
        for turn in TURNS:
            out.write((json.dumps(boards[turn], ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    print(path, path.stat().st_size)
    context = {
        "lists": json.loads((ROOT / "me-lists-arrival.json").read_text(encoding="utf-8")),
        "me_power_floor": memory,
        "later_uses": later,
        "recorded": {str(turn): [[row["reason"], row["key"]] for row in sorted(rows[turn], key=lambda each: each["seq"])]
                     for turn in TURNS},
    }
    target = FIXTURES / "n1b-427-cl-spam-context-1204.json"
    target.write_text(json.dumps(context, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(target, target.stat().st_size)


if __name__ == "__main__":
    main()
