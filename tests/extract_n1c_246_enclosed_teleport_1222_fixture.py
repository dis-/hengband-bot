"""Freeze n1-c life-246's stop: the absorbed Teleportation cast 13 times on a list shown once.

Source: n1-c life-246 (Zombie Magic-Eater Lv33, HP 657) on the viewing server, stopped with
``stuck-prompt:stuck:enclosed-teleport`` on Angband 38F (random quest 45) at 2026-12-22 00:38:12.
The capture was copied to C:/hengband-backups/state-logs/n1c-246-enclosed-teleport-20261222/n1c246encl.tgz
(captures/20261222-003812-stuck-prompt-stuck-enclosed-teleport/):

 * ``state.jsonl.gz``: the last player-turn boards; kept: the boards of the ``mAe`` decisions;
 * ``bot-decisions.jsonl.gz``: kept: every decision's (sequence, turn, reason, key, position);
 * ``policy-state.json.gz``: the checkpoint's shown device lists ``_me_device_lists``;
 * ``control-at-stop.json.gz``: the screen at the stop (the open power prompt); kept: its lines
   and input context.

Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1c_246_enclosed_teleport_1222_fixture.py <capture-dir>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "n1c-246-enclosed-teleport-1222"
KEY = "mAe"
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    root = Path(sys.argv[1])
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                  "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                  "messages": row.get("messages") or []}
                 for row in _rows(root / "bot-decisions.jsonl.gz")]
    turns = {row["turn"] for row in decisions if row["key"] == KEY}
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw.get("turn") in turns]
    with gzip.open(root / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    with gzip.open(root / "control-at-stop.json.gz", "rt", encoding="utf-8") as stream:
        control = json.load(stream)
    case = {"source": "20261222-003812-stuck-prompt-stuck-enclosed-teleport", "boards": boards,
            "decisions": decisions, "me_device_lists": state["state"]["_me_device_lists"],
            "stop_screen": {"input_context": control["screen"]["input_context"],
                            "lines": [line.rstrip() for line in control["screen"]["lines"][:24]]}}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "case.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(boards)} boards, {len(decisions)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
