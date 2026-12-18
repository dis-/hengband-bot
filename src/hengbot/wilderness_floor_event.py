"""The board the game's dungeon-0 floor bug left: one event for the watcher.  Record only.

recall_stairs keeps the bot off the stairs while Recall counts down; when the bug happened anyway
(an earlier build, the lethal exception, a stair the guard does not know), the character stands
on dungeon id 0 (Wilderness) at a level above 0 outside a quest (「荒野 N階」), and every later
save of it fails to load (dungeon-record.cpp:44 "Invalid dungeon level: 0").  The game repairs
nothing; the owner has to know, so the first such board of a life appends one line to the slot's
``events.jsonl`` (the soak runner's file, linux_soak.py ``Instance.log``, the same fields) with
``event`` ``EVENT``, and the bot keeps playing.

Once per life: the line is written only when ``<life>/jsonlog/MARKER`` does not exist, and the
marker is written with it, so a restarted bot process of the same life writes nothing more.  A
summary path outside ``<slot>/life-NNN/jsonlog/`` (a local run) writes nothing.  Never raises
(cli ``_record_life``).
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from hengbot import deep_metrics_copy, life_records, sol_events
from hengbot.dungeon_knowledge import WILDERNESS_DUNGEON_ID

EVENT = "save-corrupt-wilderness-floor"
EVENTS_FILE = "events.jsonl"      # linux_soak.py ``Instance.events``
MARKER = "save-corrupt-wilderness-floor.json"
_LIFE = re.compile(r"^life-(\d+)$")


def corrupt_floor(snapshot) -> bool:
    """The board is the bug's floor: dungeon 0 at a level above 0, outside a quest."""
    dungeon_id, level, quest_id = snapshot.floor_key
    return (dungeon_id == WILDERNESS_DUNGEON_ID and level > 0 and quest_id == 0
            and not snapshot.inside_arena)


def observe(policy, snapshot) -> bool:
    """Append the event on the first such board of this life; True when written."""
    if not corrupt_floor(snapshot):
        return False
    summary = getattr(policy, life_records.PATH, None)
    if summary is None:
        return False
    jsonlog = Path(summary).parent
    life = _LIFE.match(jsonlog.parent.name)
    if jsonlog.name != deep_metrics_copy.JSONLOG or life is None:
        return False
    marker = jsonlog / MARKER
    if marker.exists():
        return False
    player = snapshot.player
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "instance": jsonlog.parent.parent.name,
        "life": int(life.group(1)), "event": EVENT, "build": deep_metrics_copy.BUILD,
        "level": player.level, "depth": snapshot.dungeon_level, "dungeon": snapshot.floor_key[0],
        "turn": snapshot.turn,
    }
    marker.write_text(sol_events.serialize_event(record) + "\n", encoding="utf-8")
    sol_events.append_event(jsonlog.parent.parent / EVENTS_FILE, record)
    print(f"<{EVENT}> {record}", flush=True)
    return True
