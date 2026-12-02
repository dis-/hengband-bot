r"""Extract tests/fixtures/n1a-546-bm-tour-1202/.

Source: n1-a life-546's loop-detected stop of 2026-12-02 10:01:17 (Rogue Lv50, turn 11028648,
build bot-06975e862), copied read-only from the viewing server's
incident-captures/20261202-100117-loop-detected/ to
C:\hengband-backups\pdca\captures\bm-tour-churn-1001-1202\:

* town-arrival/ (the checkpoint of 09:51:09, turn 11021352) and all 456 journal rows the capture
  kept (its journal reached the 16 MiB cap at decision 1933, turn 11023313);
* ring/ring-tail.jsonl.gz: the capture's live snapshot generation (snapshots-current, a gzip tail
  decoded from its first whole member on the server), turns 11022325-11028648.  The fixture keeps
  its records after the journal's last turn up to ``LAST_RING_ROW``: the Home lists and other
  knowledge rows, and the two Black Market pages of the churn (``BOARD_ROWS``).

    python tests/extract_n1a_546_bm_tour_1202_fixture.py [capture directory]
"""
import json
import gzip
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\bm-tour-churn-1001-1202")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-bm-tour-1202"
ROWS = 456
JOURNAL_END_TURN = 11023313
# The Black Market pages before the Home takes of 11027447 and 11027615 (ring rows).
BOARD_ROWS = (1497, 1509)
LAST_RING_ROW = 1509


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261202-100117-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    lines = [line for line in gzip.open(source / "ring" / "ring-tail.jsonl.gz", "rt",
                                        encoding="utf-8") if line.strip()]
    kept = []
    for index, line in enumerate(lines[:LAST_RING_ROW + 1]):
        record = json.loads(line)
        if record.get("turn", 0) <= JOURNAL_END_TURN:
            continue
        if record.get("type") == "knowledge" or index in BOARD_ROWS:
            kept.append({"ring_row": index, "line": line.rstrip("\n")})
    (TARGET / "ring.jsonl.xz").write_bytes(lzma.compress(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in kept).encode("utf-8"),
        preset=PRESET))
    print(ROWS, len(kept), sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
