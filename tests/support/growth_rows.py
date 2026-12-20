"""The 2026-12-20 growth rows taken as met, for the recorded boards written before them.

DECLARED CONSTRUCTED: the max HP row of Angband 80F+ (max_hp_gate, 800) and the level row of
Angband 45-49F (level_gate, Lv37 while the 50F row is unmet) read the character's permanent max HP
and level.  A recording made before 2026-12-20 on such a floor below the row (n1-b life-461 on 88F
at 791, n1-b life-423 on 90F at 741, ...) now starts the ordinary ``resist-gap`` town return or
holds the descent, and the rule its test was written for is never reached.  These tests take both
rows as met (``max_hp_gate.met`` True, ``level_gate.holds`` False) for the whole module, so the
board is decided as it was recorded -- the HP and the level themselves unchanged, since a raised
max HP would also move every HP-ratio threshold the tests read.  The rows' own behaviour is
tests/test_max_hp_gate_1220.py and tests/test_level_gate_1220.py.

A module opts in with ``from support.growth_rows import setUpModule, tearDownModule``; the patch
starts before any setUpClass/setUp of the module and ends after its last test.
"""
from __future__ import annotations

from contextlib import ExitStack
from unittest import mock

_STACK: list[ExitStack] = []


def start() -> None:
    from hengbot import level_gate, max_hp_gate

    stack = ExitStack()
    stack.enter_context(mock.patch.object(max_hp_gate, "met", return_value=True))
    stack.enter_context(mock.patch.object(level_gate, "holds", return_value=False))
    _STACK.append(stack)


def stop() -> None:
    while _STACK:
        _STACK.pop().close()


def setUpModule() -> None:  # noqa: N802 -- unittest's module fixture name
    start()


def tearDownModule() -> None:  # noqa: N802
    stop()
