"""Make tests/fixtures/n1d-035-search-0102.pkl.xz (test_town_choose_key_slow_0102_recorded).

Usage, PYTHONPATH=src;tests;. :
    python -X utf8 tests/extract_n1d_035_search_0102_fixture.py <town-arrival visit> <out>

The visit is n1-d life-035's recorded town arrival (pdca/town-choose-key-slow-0102/visits,
n1-d-20270102-103022), replayed through ``choose_key``.  Written: the positional arguments
``_search_memory_key`` was given for the visit's first ordinary search, the search's own inputs.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
from pathlib import Path
import pickle
import sys
from tempfile import TemporaryDirectory

from hengbot import warrior_optimization
from hengbot.policy import staged_prompt_chain_matches
import replay_town_arrival

ITEMS, FINALE = 0, 18


def first_search(visit: Path, scratch: Path) -> tuple:
    keyed = warrior_optimization._search_memory_key
    calls = []

    def noted(*arguments, **named):
        if not arguments[FINALE]:
            calls.append(arguments)
        return keyed(*arguments, **named)

    warrior_optimization._search_memory_key = noted
    policy = replay_town_arrival.restore(visit, scratch)
    replay_town_arrival.adopt_calibration(
        policy, visit / replay_town_arrival.SIDECAR_DIRECTORY / "_character_calibration_path", scratch)
    policy._in_store_ops_enabled = True
    driver = replay_town_arrival.cli_driver(scratch)
    for _row, supply in replay_town_arrival.live_decisions(policy, visit, scratch, driver):
        with contextlib.redirect_stdout(io.StringIO()):
            board = supply()
            key = driver(policy, board, policy.choose_key(board))
        if calls:
            return calls[0]
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
    raise SystemExit("no ordinary search in the visit")


def main(visit, out):
    with TemporaryDirectory() as raw:
        arguments = first_search(Path(visit), Path(raw))
    Path(out).write_bytes(lzma.compress(
        pickle.dumps(arguments, protocol=4), preset=9 | lzma.PRESET_EXTREME))
    print(len(arguments[ITEMS]), "pieces")


if __name__ == "__main__":
    main(*sys.argv[1:])
