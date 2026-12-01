r"""Extract tests/fixtures/n1a-546-realm-spell-key-1201/ (tests/test_n1a_546_realm_spell_key_1201_recorded.py).

Source: n1-a life-546's owner-halt ``loop-detected`` of 2026-12-01 16:00:11 (Rogue Lv50, Angband
90F, turn 10641128, build bot-84dd5fdf0), copied read-only from the viewing server's
incident-captures/20261201-160011-loop-detected/ (and jsonlog/bot-decisions.jsonl) to
C:\hengband-backups\pdca\captures\realm-spell-key-1201\.

The fixture keeps the town-arrival checkpoint of 15:59:26 (``policy.pkl``, turn 10638262) and all
94 journal rows of that town visit, which end on the recall's wait (decision 4734,
tests/support/town_arrival_fixture.extract).  The dive's decisions 4735-4791 and the stop board
(4792) have no journal row (the journal covers the town visit), so they are appended, DECLARED
CONSTRUCTED: each row's inputs are the live snapshot log's records since the previous decision's
board (snapshots/snapshots-current.jsonl.gz: the ``spell_list`` a cast drew, then the board),
matched to the live decision row by turn, position and messages; its key and reason are the
live decision's; the board carries the completed operation of the previous live decision (its
owner is that decision's reason; the receipt's refusal is ``failed:realm-spell`` when the board
shows 「呪文をうまく唱えられなかった！」, else None, as realm_spells_input read the live ones) and the
CLI latches of the last journal row.

    python tests/extract_n1a_546_realm_spell_key_1201_fixture.py [capture directory]
"""
import json
import lzma
import sys
import zlib
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\realm-spell-key-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-realm-spell-key-1201"
ROWS = 94
FIRST_DIVE, STOP = 4735, 4792
STOP_TURN = 10641128
CAST_FAILED_MESSAGE = "呪文をうまく唱えられなかった！"


def tail_records(path: Path) -> list[tuple[str, dict]]:
    """(line, record) of a live generation tail: the copy starts inside a gzip member, so the
    members from the first whole one on are decoded."""
    data = path.read_bytes()
    position, chunks = data.find(b"\x1f\x8b\x08"), []
    while 0 <= position < len(data):
        member = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            chunks.append(member.decompress(data[position:]))
        except zlib.error:
            position = data.find(b"\x1f\x8b\x08", position + 1)
            continue
        if not member.unused_data:
            break
        position = len(data) - len(member.unused_data)
    records = []
    for line in b"".join(chunks).decode("utf-8", errors="replace").splitlines():
        try:
            records.append((line, json.loads(line)))
        except ValueError:
            continue
    return records


def _matches(record, decision) -> bool:
    return (record.get("type") == "player_turn" and record["turn"] == decision["turn"]
            and (record["player"]["y"], record["player"]["x"])
            == (decision["position"]["y"], decision["position"]["x"])
            and (record.get("messages") or []) == (decision.get("messages") or []))


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    capture = next((source / "incident-captures").glob("20261201-160011-*"))
    extract(capture / "town-arrival", TARGET, ROWS)
    journal = lzma.decompress((TARGET / "journal.jsonl.xz").read_bytes()).decode("utf-8")
    last = json.loads(journal.splitlines()[-1])
    assert last["decision_sequence"] == FIRST_DIVE - 1, last["decision_sequence"]
    decisions = []
    with (source / "jsonlog" / "bot-decisions.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if FIRST_DIVE <= row["decision_sequence"] <= STOP:
                decisions.append(row)
    records = tail_records(capture / "snapshots" / "snapshots-current.jsonl.gz")
    last_board = json.loads(last["line"])
    position = max(index for index, (_line, record) in enumerate(records)
                   if record.get("type") == "player_turn" and record["turn"] == last_board["turn"]
                   and record["player"]["x"] == last_board["player"]["x"]) + 1
    previous = last
    for decision in decisions:
        inputs = []
        while True:
            line, record = records[position]
            position += 1
            inputs.append(line)
            if _matches(record, decision):
                break
        board = dict(record)
        failed = any(CAST_FAILED_MESSAGE in message for message in board.get("messages") or [])
        board["_completed_operation_owner"] = previous["reason"]
        board["_completed_operation_sequence"] = previous["decision_sequence"]
        board["_completed_operation_receipt"] = {
            "owner": previous["reason"], "sequence": previous["decision_sequence"],
            "refusal": "failed:realm-spell" if failed and previous["reason"].startswith(
                "realm-spell:") else None}
        line = json.dumps(board, ensure_ascii=False)
        stop = decision["decision_sequence"] == STOP
        journal += json.dumps({
            "inputs": inputs[:-1] + [line], "cli_latches": last["cli_latches"],
            "store_screen_verified": None, "line": line,
            "key": None if stop else decision["key"], "reason": decision["reason"],
            "decision_sequence": decision["decision_sequence"]}, ensure_ascii=False) + "\n"
        previous = decision
    assert json.loads(journal.splitlines()[-1])["line"] and record["turn"] == STOP_TURN
    (TARGET / "journal.jsonl.xz").write_bytes(lzma.compress(journal.encode("utf-8"), preset=PRESET))
    print(len(journal.splitlines()), sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
