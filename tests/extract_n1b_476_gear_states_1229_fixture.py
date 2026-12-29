"""Make tests/fixtures/n1b-476-gear-states-1229.json.gz (test_town_slow_1229_recorded).

Usage, in a checkout of c38834aa39 (the build before the repair), PYTHONPATH=src;tests;. :
    python -X utf8 tests/extract_n1b_476_gear_states_1229_fixture.py <loadout-worker-job.pkl> <out>

The job is n1-b life-476's own search request (jsonlog/loadout-worker-job.pkl, copied 2026-12-29
07:37): the catalogue the town's inline search ran on.  The live catalogue had just crossed the
exact search's limit (44 items), so the first 43 are searched, the worn ones first.  Written: what
each ``_gear_states`` call of that search was given and what that build answered.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import pickle
import sys

from hengbot import warrior_loadout_search as search
from hengbot.warrior_optimization import WarriorEvaluatorCache, prepare_warrior_optimization

ITEMS = 43


def digest(states) -> str:
    body = json.dumps([[[slot, item.id] for slot, item in state.slots] for state in states])
    return hashlib.sha256(body.encode()).hexdigest()


def main(job_path, out):
    job = pickle.loads(Path(job_path).read_bytes())
    worn = [item for item in job["items"] if item.origin == "equipped"]
    rest = [item for item in job["items"] if item.origin != "equipped"]
    items = tuple(worn + rest[:ITEMS - len(worn)])
    calls = []
    original = search._gear_states

    def recording(legal, **given):
        states, truncated = original(legal, **given)
        calls.append({
            "legal": [item.id for item in legal],
            "hand_mode": given["hand_mode"],
            "current_by_slot": given["current_by_slot"],
            "current_item_ids": sorted(given["current_item_ids"]),
            "pinned": {slot: item.id for slot, item in given["pinned"].items()},
            "require_light": given["require_light"],
            "required_flags": sorted(given["required_flags"]),
            "mana_class_id": given["mana_class_id"],
            "states": len(states), "truncated": truncated, "digest": digest(states),
        })
        return states, truncated

    search._gear_states = recording
    inputs = {name: value for name, value in job["inputs"].items() if name != "finale_orders"}
    prepare_warrior_optimization(
        job["snapshot"], items, job["knowledge"], **inputs, search_memory=None,
        evaluator_cache=WarriorEvaluatorCache(), timeout_seconds=600)
    row = {"items": [asdict(item) for item in items], "calls": calls}
    text = json.dumps(row, ensure_ascii=False, default=sorted)
    Path(out).write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
    print([(call["hand_mode"], call["states"], call["truncated"]) for call in calls])


if __name__ == "__main__":
    main(*sys.argv[1:])
