"""A replayable checkpoint of the Angband 80F+ floors left by a stuck exit.  Record only.

Coordinator 2026-12-20 (deep-recall-capture-1220, after the read-only measurement in
C:/hengband-backups/pdca/deep-recall-stuck-1220): ``stuck:deep-recall`` is about half of the
80-90F Recalls of every life, winners included (n1-c 239 253/436, n1-c 242 89/204, n1-d 011
116/238, n1-e 020 72/248, n1-b 459 454/663, n1-a 550 30/69), 117 of the 221 measured reads came
within 40 game turns of the bot's own *Destruction* flash, and only one of them could be replayed:
the decision log rotates in minutes on those floors and no policy checkpoint was kept.  The
owner's standing priority is the 80F+ exploration's efficiency (2026-12-14, 2026-12-11 "use Stone
to Mud in destroyed areas").

This is the town-arrival recorder (town_arrival_checkpoint ``TownArrivalRecorder``) over another
scope, with the same files (``policy.pkl``, ``board.json``, ``arrival.json``, the sidecars, the
decision journal) under ``<jsonlog>/deep-floor/<floor visit>/``, so
``tests/replay_town_arrival.py``'s ``restore``/``decisions`` replay one the same way:

* every Angband floor from ``FROM_DEPTH`` begins a visit on its first board (the pre-decision
  checkpoint), and its decisions are journalled until the character leaves it;
* a floor whose decision read a stuck exit (``stuck_exit``: the stuck ladder's Recall, the
  destroyed circle's Recall, or a town return started by one of them or by the explored dead
  end) is marked with ``EXIT_FILE`` and kept; any other floor is deleted when it is left;
* at most ``KEEP_FLOORS`` marked floors are kept, the newest.

Nothing here is read on the decision path.  The checkpoint is written and released inside
``_begin`` (latch_onset_capture ``checkpoint_bytes`` returns bytes that are written and dropped),
so no second copy of the policy state stays in memory after the write.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from hengbot.model import DUNGEON_ANGBAND
from hengbot.town_arrival_checkpoint import TownArrivalRecorder, _warn, visits

DIRECTORY = "deep-floor"
# Angband's 80-90F band (the speed ring's generation depth, owner 2026-11-27) and below.
FROM_DEPTH = 80
# The newest marked floors kept per life.  n1-c life-244 read 82 stuck exits in about 21 hours of
# Angband 80-90F (2026-12-19..20, deep-recall-stuck-1220), about 4 an hour, so 12 hold about the
# last three hours of the band.  Measured 2026-12-20 on the recorded n1-a life-550 90F floor
# (tests/test_deep_floor_capture_1220_recorded.py): 27.7 MB a capture -- policy.pkl 19.6 MB, the
# sidecars 5.2 MB, the journal 2.9 MB for 330 decisions (``JOURNAL_LIMIT_BYTES`` caps it at 16 MB)
# -- and 391 ms to write the checkpoint on the floor's first board.  12 kept are about 0.33 GB a
# life, 1.7 GB for the five viewing bots (the server has about 20 GB free); the floor in progress
# adds one capture, deleted when it is left without a stuck exit.
KEEP_FLOORS = 12
EXIT_FILE = "exit.json"


def stuck_exit(policy) -> str | None:
    """The stuck exit this decision made, or None: a Recall read by the stuck ladder or the
    destroyed circle, or a town return they or the explored dead end started."""
    from hengbot import deep_teleport, explored_floor, sealed_pocket  # import cycle
    reason = (policy.last_reason or "").removesuffix(deep_teleport.CAST_SUFFIX)
    if reason in (deep_teleport.STUCK_RECALL_REASON, sealed_pocket.RECALL_REASON):
        return reason
    trigger = getattr(policy, "_last_return_trigger", None)
    if getattr(policy, "_returning_to_town", False) and trigger in (
            deep_teleport.STUCK_RECALL_REASON, sealed_pocket.RECALL_REASON, explored_floor.TRIGGER):
        return trigger
    return None


class DeepFloorRecorder(TownArrivalRecorder):
    """The town-arrival recorder over the Angband floors from ``FROM_DEPTH``."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self._floor = None

    def _in_scope(self, snapshot) -> bool:
        return (not snapshot.in_town and snapshot.floor_key[0] == DUNGEON_ANGBAND
                and snapshot.dungeon_level >= FROM_DEPTH)

    def _arrives(self, policy, snapshot, first_board: bool) -> bool:
        floor = tuple(snapshot.floor_key)
        fresh = first_board or floor != self._floor
        self._floor = floor
        return fresh

    def _left(self) -> None:
        if self.visit is not None and not (self.visit / EXIT_FILE).is_file():
            shutil.rmtree(self.visit, ignore_errors=True)
        self.visit = None
        self._floor = None

    def _prune(self) -> None:
        kept = []
        for visit in visits(self.root):
            if (visit / EXIT_FILE).is_file():
                kept.append(visit)
            elif visit != self.visit:
                shutil.rmtree(visit, ignore_errors=True)
        for old in kept[:-KEEP_FLOORS]:
            shutil.rmtree(old, ignore_errors=True)

    def decided(self, policy, key) -> None:
        visit = self.visit
        super().decided(policy, key)
        if visit is None or (visit / EXIT_FILE).is_file():
            return
        exit_reason = stuck_exit(policy)
        if exit_reason is None:
            return
        record = {"exit": exit_reason, "reason": policy.last_reason, "key": key,
                  "decision_sequence": policy._decision_sequence,
                  "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        try:
            (visit / EXIT_FILE).write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            _warn("mark the deep floor's stuck exit", exc)
            return
        self._prune()
