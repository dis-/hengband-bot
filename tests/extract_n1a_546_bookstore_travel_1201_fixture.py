r"""Extract tests/fixtures/n1a-546-bookstore-travel-1201/.

Source: n1-a life-546's crash:IndexError of 2026-12-01 14:33:51 (Rogue Lv50, build bot-d01771cf6,
turn 10618660), copied read-only from the viewing server's
incident-captures/20261201-143347-unhandled-exception/ to
C:\hengband-backups\pdca\captures\store-travel-index-1201\.

The fixture keeps the town-arrival checkpoint of 14:33:20 (``policy.pkl``, turn 10618192), all 33
journal rows of the visit and the sidecar files (tests/support/town_arrival_fixture.extract).  The
crash board itself has no journal row (the decision raised before the journal wrote it), so a 34th
row is appended, DECLARED CONSTRUCTED: its one input is the last snapshot of the capture's live
generation tail (snapshots/snapshots-current.jsonl.gz, turn 10618660, the board outside the Magic
shop after ``shop:sale-inscription-unavailable-leave``), with the CLI latches of row 32 and no
store screen, the shape of the recorded outside rows (row 29).

    python tests/extract_n1a_546_bookstore_travel_1201_fixture.py [capture directory]
"""
import json
import lzma
import sys
import zlib
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\store-travel-index-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-bookstore-travel-1201"
ROWS = 33
CRASH_TURN = 10618660


def tail_snapshots(path: Path) -> list[str]:
    """The snapshot lines of a live generation tail: the copy starts inside a gzip member, so the
    members from the first whole one on are decoded."""
    data = path.read_bytes()
    data = data[data.find(b"\x1f\x8b\x08"):]
    out = b""
    while data:
        member = zlib.decompressobj(31)
        out += member.decompress(data)
        data = member.unused_data
    return out.decode("utf-8").splitlines()


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    capture = next(source.glob("20261201-143347-*"))
    extract(capture / "town-arrival", TARGET, ROWS)
    crash = tail_snapshots(capture / "snapshots" / "snapshots-current.jsonl.gz")[-1]
    assert json.loads(crash)["turn"] == CRASH_TURN
    journal = lzma.decompress((TARGET / "journal.jsonl.xz").read_bytes()).decode("utf-8")
    last = json.loads(journal.splitlines()[-1])
    row = {"inputs": [crash], "cli_latches": last["cli_latches"], "store_screen_verified": None,
           "line": crash, "key": None, "reason": "crash:IndexError: tuple index out of range",
           "decision_sequence": last["decision_sequence"] + 1}
    journal += json.dumps(row, ensure_ascii=False) + "\n"
    (TARGET / "journal.jsonl.xz").write_bytes(lzma.compress(journal.encode("utf-8"), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
