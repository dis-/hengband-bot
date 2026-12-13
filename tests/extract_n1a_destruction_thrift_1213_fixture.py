"""Build tests/fixtures/n1a-destruction-thrift-1213/ (n1-a life-546, Angband 56-57F and 54F,
2026-12-13 17:49-17:59: the *Destruction* thrift's boards).

Source: the player_turn lines of n1-a life-546's snapshot ring (snapshots-20261213-181008-20919e
.jsonl.gz, the copy the supervisor took at 18:10) and the live decisions (bot-decisions.jsonl) of
the same windows.  Three windows, each from the first board the replay needs:

- ``emergency``: 57F, 20407971-20408421 (the floor's first board to 17:50:14, policy_combat._emergency_item, HP 906/1129).
- ``group``: 56F, 20410039-20410138 (the floor's first board to 17:51:28, the sensed group use on
  the 魔力ハウンド pack and the sleeping ドラウグル・ワイト).
- ``lone``: 54F, 20415881-20415921 (the floor's first board to 17:59:14, the sensed use on
  死天使『アズリエル』 asleep at 17).

Usage: python tests/extract_n1a_destruction_thrift_1213_fixture.py <ring.jsonl.gz> <bot-decisions.jsonl>
"""
from __future__ import annotations

import json
import lzma
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fixtures" / "n1a-destruction-thrift-1213"
WINDOWS = {"emergency": (20407971, 20408421), "group": (20410039, 20410138),
           "lone": (20415881, 20415921)}


def _window(turn: int) -> str | None:
    return next((name for name, (first, last) in WINDOWS.items() if first <= turn <= last), None)


def main(ring: str, decisions: str) -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "src")]
    from tests.extract_finale_serpent_death_1124_fixture import ring_lines

    boards = {name: [] for name in WINDOWS}
    for line in ring_lines(Path(ring)):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        name = _window(row.get("turn", 0)) if row.get("type") == "player_turn" else None
        if name is not None:
            boards[name].append(row)
    live = []
    with open(decisions, encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if _window(row.get("turn") or 0) is not None:
                live.append([row["turn"], row.get("reason"), row.get("key")])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(boards, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
    (OUT / "live-decisions.json.xz").write_bytes(lzma.compress(
        json.dumps(live, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
    print({name: len(rows) for name, rows in boards.items()}, len(live))


if __name__ == "__main__":
    main(*sys.argv[1:3])
