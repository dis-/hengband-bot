"""Cut the fixture of tests/test_n1a_550_finale_hold_1228_recorded.py: ``state.jsonl.gz`` whole, of the
stationary:exhausted:angband-finale:hold capture of n1-a life-550, Angband 99F 2026-12-28 03:49:21
(captures/20261228-034921-stationary-exhausted-angband-finale-hold).
Run: python tests/extract_n1a_550_finale_hold_1228_fixture.py <capture dir>
"""
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-finale-hold-1228"

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(sys.argv[1]) / "state.jsonl.gz", OUT / "state.jsonl.gz")
