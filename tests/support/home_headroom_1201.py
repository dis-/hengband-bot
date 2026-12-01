"""The Home rules as they stood before 2026-12-01's head-room fix, for replays recorded under them.

The fix (tests/test_n1a_546_home_headroom_1201_recorded.py) changes the decisions of recorded
town visits at a full Home: the Home page's count is read in every town, a deposit that joins a
Home stack begins no relief, chests and sensed-average gear are shed, and the cap tidy runs with
the pack at its reserve.  A test that pins another fix on such a visit replays it under the old
rules with ``before_head_room()`` (DECLARED CONSTRUCTED in that test).
"""
from contextlib import ExitStack, contextmanager
from unittest import mock

from hengbot import home_cap, item_fate
from hengbot.policy import HengbotPolicy


def _town_keyed_home_is_full(policy, snapshot):
    store = getattr(snapshot, "store", None)
    if (store is not None and store.store_type == 7
            and isinstance(store.stock_num, int) and isinstance(store.capacity, int)
            and store.capacity > 0 and store.stock_num >= store.capacity):
        return True
    fact = getattr(policy, "_home_capacity_observation", None)
    return bool(fact and fact[1] > 0 and fact[0] >= fact[1]
                and fact[2] == policy._effective_town_id(snapshot))


def _reserve_bound_batch(policy, snapshot, relief):
    return bool(relief.remaining > 0 and not item_fate.home_take_blocked(snapshot)
                and not policy._inventory_overweight(snapshot))


_BEGIN = home_cap.begin


def _reserve_bound_begin(policy, snapshot):
    """home_cap.begin before 2026-12-01: no tidy while a take would cut into the pack's reserve."""
    if item_fate.home_take_blocked(snapshot):
        return False
    return _BEGIN(policy, snapshot)


@contextmanager
def before_head_room():
    with ExitStack() as stack:
        stack.enter_context(mock.patch.object(HengbotPolicy, "_home_is_full", _town_keyed_home_is_full))
        stack.enter_context(mock.patch.object(home_cap, "deposit_needs_entry", return_value=True))
        stack.enter_context(mock.patch.object(home_cap, "begin_for_full_home", return_value=False))
        stack.enter_context(mock.patch.object(home_cap, "begin", _reserve_bound_begin))
        stack.enter_context(mock.patch.object(home_cap, "batch_grows", _reserve_bound_batch))
        stack.enter_context(mock.patch.object(item_fate, "settled_at_home", return_value=None))
        stack.enter_context(mock.patch.object(item_fate, "sensed_plain", return_value=False))
        yield
