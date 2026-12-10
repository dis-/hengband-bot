"""Extract tests/fixtures/n1b-453-q34-1211/.

Source: the first incident capture of n1-b life-453 (Mindflayer Magic-Eater, build
bot-12ab94126, 2026-12-11 05:09:43, quest:blocked:fixed-target-not-visible in Q34), copied
read-only from the viewing server to C:/hengband-backups/pdca/captures/n1b-453-1211/.

Kept: the capture's town-arrival checkpoint (``policy.pkl``, the birth board at turn 1), the
journal, the sidecar files the restored policy reads (base64) and ``floor.jsonl`` -- the
recorded boards from the snapshot ring from the Q34 floor on.  All xz-compressed.

    python tests/extract_n1b_453_q34_1211_fixture.py
"""
import base64
import gzip
import json
import lzma
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/pdca/captures/n1b-453-1211/life-453/incident-captures/"
               "20261211-050943-quest-blocked-fixed-target-not-visible")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-453-q34-1211"
LEFT_OUT = {"_loadout_report_path"}
PRESET = 9 | lzma.PRESET_EXTREME
QUEST = 34


def main() -> None:
    visit = CAPTURE / "town-arrival"
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "policy.pkl.xz").write_bytes(
        lzma.compress((visit / "policy.pkl").read_bytes(), preset=PRESET))
    (FIXTURE / "journal.jsonl.xz").write_bytes(
        lzma.compress(gzip.decompress((visit / "journal.jsonl.gz").read_bytes()), preset=PRESET))
    manifest = json.loads((visit / "sidecars.json").read_text(encoding="utf-8"))
    files = {}
    for role, entry in manifest.items():
        if role in LEFT_OUT:
            manifest[role] = {**entry, "copied": False, "reason": "left-out"}
        elif entry.get("copied"):
            files[role] = base64.b64encode((visit / "sidecars" / role).read_bytes()).decode("ascii")
    (FIXTURE / "sidecars.json.xz").write_bytes(lzma.compress(json.dumps(
        {"manifest": manifest, "files": files}, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    rows = []
    with gzip.open(CAPTURE / "snapshots/snapshots-current.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") in {"player_turn", "knowledge"}:
                rows.append(line)
    start = next(i for i, line in enumerate(rows)
                 if (json.loads(line).get("floor") or {}).get("quest_id") == QUEST)
    (FIXTURE / "floor.jsonl.xz").write_bytes(lzma.compress(
        ("\n".join(rows[start:]) + "\n").encode("utf-8"), preset=PRESET))
    print({path.name: path.stat().st_size for path in FIXTURE.iterdir()})


if __name__ == "__main__":
    main()
