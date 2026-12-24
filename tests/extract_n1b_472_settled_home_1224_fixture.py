"""Extract tests/fixtures/n1b-472-settled-home-1224/ (tests/test_n1b_472_settled_home_1224_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv26), the stop of 2026-12-24 06:13:14
(town:blocked:stage-deadline:home).  The capture holds the decisions and the boards but no
restorable policy, so the last visit's checkpoint was REBUILT: a fresh policy was fed the
process's own decision log and responses from its first decision (05:55:46) by ``replay472.py``
and saved at the last arrival.  Everything is in
C:/hengband-backups/state-logs/n1b-472-settled-home-20261224/:

  cap.tgz (the stop's capture)     sha256 05cad08d052ef810e13eaa15ca7a485f6883c56b55ea09eab1fd4e73312f597d
  rows.jsonl.gz (7,284 decisions)  sha256 a68379f32764d62781a1cdb5b3ac671e2c3374002e92f1aa64928aa6d31ac70d
  snap2.jsonl.gz (their responses) sha256 5e9a510bc6bd672ff4490fbb2615aa0de8df24928b4e5a4e0dc2e74c8f94f207
  rebuilt/policy.pkl               sha256 a3c92e24fb79e86db9ed05c0939df34dbcd76330b21ce65148d7bdd3263ee62c
  rebuilt/journal.jsonl.gz         sha256 fda55c7b1632365fdf9000a55b3346146265b9dd13f55ca8163e8749e01f8399
  rebuilt/sidecars.json            sha256 8419a632d3bd1aef29c9588b0811439634cd99aca032dd95f5a616bcce2f6f33

Kept: the visit's first ``ROWS`` of 191 rows (the Home entered at rows 127, 130, 133, 136, 139,
142 and 145 at one gold, pack and listing) and every copied sidecar.

    python tests/extract_n1b_472_settled_home_1224_fixture.py <directory holding rebuilt/>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import extract  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-settled-home-1224"
ROWS = 146


if __name__ == "__main__":
    extract(Path(sys.argv[1]) / "rebuilt", FIXTURE, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))
