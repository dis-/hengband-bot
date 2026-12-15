"""Extract tests/fixtures/town-end-adopt-1215/n1a-550-1621/ (tests/test_town_end_adopt_1215_recorded.py).

Source: the viewing server's incident capture of n1-a life-550 (Amberite Chaos Warrior Lv1),
``~/hengbot-soak/n1-a/life-550/incident-captures/20261215-162129-town-blocked-survival-food_ready``
(copied read-only): town:blocked:survival:food_ready at 2026-12-15 16:21:29, journal rows 0-10
(the stop is row 10).

Kept: the town-arrival checkpoint (``policy.pkl``), every journal row and the sidecar files the
restored policy reads (base64), all xz-compressed.  The loadout report (an append-only log the
policy only writes) is left out.

    python tests/extract_town_end_adopt_1215_fixture.py <incident capture directory>
"""
import base64
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURES = Path(__file__).with_name("fixtures") / "town-end-adopt-1215" / "n1a-550-1621"
LEFT_OUT = {"_loadout_report_path"}
PRESET = 9 | lzma.PRESET_EXTREME


def main() -> None:
    visit = Path(sys.argv[1]) / "town-arrival"
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (FIXTURES / "policy.pkl.xz").write_bytes(
        lzma.compress((visit / "policy.pkl").read_bytes(), preset=PRESET))
    journal = gzip.decompress((visit / "journal.jsonl.gz").read_bytes())
    (FIXTURES / "journal.jsonl.xz").write_bytes(lzma.compress(journal, preset=PRESET))
    manifest = json.loads((visit / "sidecars.json").read_text(encoding="utf-8"))
    files = {}
    for role, entry in manifest.items():
        if role in LEFT_OUT:
            manifest[role] = {**entry, "copied": False, "reason": "left-out"}
        elif entry.get("copied"):
            files[role] = base64.b64encode((visit / "sidecars" / role).read_bytes()).decode("ascii")
    (FIXTURES / "sidecars.json.xz").write_bytes(lzma.compress(json.dumps(
        {"manifest": manifest, "files": files}, ensure_ascii=False).encode("utf-8"),
        preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURES.iterdir()))


if __name__ == "__main__":
    main()
