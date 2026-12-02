"""How many of an optional Black Market potion the pack and the Home may hold: one answer.

Owner 2026-11-05 「資金に余裕があるとき闇市で購入する」 made the Potions of Speed, Healing and
Resistance optional Black Market buys (policy_shop ``_black_market_optional_purchase``), each
shelf bought out.  Nothing compared the buy with what the pack and the Home already held: the
pack keeps a carry target of each (the retention: ``_carry_strategy_potion_target`` for Speed and
Healing, ``EMERGENCY_POTION_CARRY_TARGET`` for Resistance), and the Home took the rest.  n1-a
life-546 2026-12-02 09:51-10:01 (the cross-town Black Market tour): with 11 Potions of
Resistance carried (target 10) and 270 at Home (Speed 1,700 and more, Healing 251), every
market's single Resistance potion was preceded by a Home take of one more (the Home-first gate,
``_procurement_missing_amount``'s fall-through answered 1 for a kind it did not name) and the
overweight pack put the purchases back at Home: take, buy, deposit in three towns until the loop
guard stopped the bot (100117 loop-detected).

Supervisor 2026-12-02 (owner delegated the in-game specs; there is no per-item Home cap in the
code): an optional Black Market potion is bought only up to
``(carry target - carried) + (carry target - Home count)``: the Home holds at most one more carry
target's worth.  The carry target is the retention's (the same count the deposit keeps), so the
Home-first take of these kinds asks the same target (``carry_shortage``).
"""
from __future__ import annotations

from typing import Any

from hengbot.model import SV_POTION_HEALING, SV_POTION_RESISTANCE, SV_POTION_SPEED, TVAL_POTION
from hengbot.policy_constants import EMERGENCY_POTION_CARRY_TARGET

OPTIONAL_POTIONS = frozenset({SV_POTION_SPEED, SV_POTION_HEALING, SV_POTION_RESISTANCE})


def _kin(policy: Any, item: Any, strategy: Any) -> frozenset[int]:
    if item.sval == SV_POTION_RESISTANCE:
        return frozenset({SV_POTION_RESISTANCE})
    return frozenset(policy._carry_strategy_potion_kin(item, strategy))


def carry_target(policy: Any, snapshot: Any, item: Any) -> int | None:
    """The pack's carry target of an optional potion (``item``'s kind), None for another ware."""
    if getattr(item, "tval", None) != TVAL_POTION or item.sval not in OPTIONAL_POTIONS:
        return None
    if item.sval == SV_POTION_RESISTANCE:
        # policy_home ``_retention_reservation_detail`` 「resistance-potion」 keeps this many.
        return EMERGENCY_POTION_CARRY_TARGET
    found = policy._carry_strategy_potion_target(
        snapshot, item, policy._carry_procurement_strategy(snapshot))
    return found[0] if found is not None else EMERGENCY_POTION_CARRY_TARGET


def carried(policy: Any, snapshot: Any, item: Any) -> int:
    kin = _kin(policy, item, policy._carry_procurement_strategy(snapshot))
    return sum(stack.count for stack in snapshot.inventory
               if stack.tval == item.tval and stack.sval in kin and getattr(stack, "aware", True))


def at_home(policy: Any, snapshot: Any, item: Any) -> int | None:
    """The Home's count of the kind, None while the Home list is not current."""
    if not policy._home_knowledge_current:
        return None
    kin = _kin(policy, item, policy._carry_procurement_strategy(snapshot))
    return sum(stack.count for stack in policy._home_knowledge_items
               if stack.tval == item.tval and stack.sval in kin)


def carry_shortage(policy: Any, snapshot: Any, item: Any) -> int | None:
    """Units the pack still wants up to its carry target (the Home-first take's shortage)."""
    target = carry_target(policy, snapshot, item)
    if target is None:
        return None
    return max(0, target - carried(policy, snapshot, item))


def purchase_allowance(policy: Any, snapshot: Any, item: Any) -> int | None:
    """Units of an optional potion a Black Market buy may add (supervisor 2026-12-02), None for
    another ware.  With the Home list not current only the pack's shortage is bought."""
    target = carry_target(policy, snapshot, item)
    if target is None:
        return None
    pack = target - carried(policy, snapshot, item)
    home = at_home(policy, snapshot, item)
    return max(0, pack if home is None else pack + target - home)
