"""How many of a supply kind a nearly full Home keeps: the one keep amount (supervisor 2026-12-07).

Owner 2026-11-19 「上限を置かない」: the Home cap tidy (home_cap) never sold a supply's spares, so a
Home of supplies stayed full.  n1-a life-546 (Amberite Rogue Lv50) 2026-12-07: the Home stood at
240 of 240 rows and every town visit ended with nothing deposited; the tidy found nothing to shed
(tests/test_n1a_546_homefull_destroy_1207_recorded.py).  Of the 240 rows, 50 were supplies: 19 rows
held 1,832 Potions of Speed, 3 rows 213 Potions of Resistance, 2 rows 190 Potions of Healing.

Supervisor 2026-12-07 (owner 2026-12-02 「仕様はある程度自由に決めてよい」; refines 11-19's no cap
for a nearly full Home only): when the Home holds capacity - ``BEGIN_MARGIN`` rows or more, the
cap tidy also sheds the supply surplus above ``keep_amount`` -- sold through the tidy's own sale
(owner 2026-11-22 「売値が付けば売る・壊すのは売れない品だけ」) -- until the Home is under
capacity - ``FLOOR_MARGIN`` rows, the kinds that free the most rows first (``window_open``,
``shed_rank``).  A row goes only when its whole stack lies past the kind's keep (a part of a stack
frees no row), and only a row the sale can carry through: not one the pack would keep in part
beyond its shortfall (``_pack_wants``), not one named like a carried stack (``_carried_name``),
not one the sale cannot tag (policy_shop ``_sale_tag_bindable``).  A pack short of its carry
target bars no row: the keep holds its restock, and the taken row is released from the shortfall
and sold whole (``release``, n1-a life-546 2026-12-07 23:01).  Its take may load the pack to the
no-slowdown line (``take_fits``).

``keep_amount`` is the one answer: the tidy reads it, and the full-Home relief's pile guard reads
``past_keep`` (policy_home ``_home_full_merge_reserved``).  No rule that stocks the Home asks for
more than the keep: the Black Market's optional potions stop at one carry target at Home
(optional_stock ``purchase_allowance``), the finale tables (angband_finale, melee_finale) at most
60 of a kind between the pack and the Home, realm_spell_book buys a book only when none is owned,
and the Rod of Recall and the other devices are bought for the pack only.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from hengbot.home_full_relief import relief_of
from hengbot.item_reservation import decision_memo
from hengbot.model import (
    SV_POTION_RESTORE_MANA, TVAL_FLASK, TVAL_FOOD, TVAL_POTION, TVAL_ROD, TVAL_SCROLL, TVAL_STAFF,
    TVAL_WAND,
)

# The rows a nearly full Home holds when the supply tidy begins, and the rows it stops under
# (supervisor 2026-12-07: capacity - 10 and capacity - 20 of the Home's 240,
# home_cap.HOME_CAPACITY, store.cpp store_get_stock_capacity).
BEGIN_MARGIN = 10
FLOOR_MARGIN = 20
# A consumable kind keeps max(CONSUMABLE_FLOOR, CONSUMABLE_CARRIES x its carry target) at Home:
# one full stack (item-entity.cpp is_similar_part: 99 a stack) and three departures' worth.
CONSUMABLE_FLOOR = 99
CONSUMABLE_CARRIES = 3
CONSUMABLE_TVALS = frozenset({TVAL_POTION, TVAL_SCROLL, TVAL_FOOD, TVAL_FLASK})
# Spare copies of each own realm book kept at Home besides the carried copies.
BOOK_SPARES = 2
# Spare devices of a kind the pack carries (the Rod of Recall and the others) kept at Home.
DEVICE_SPARES = 2
DEVICE_TVALS = frozenset({TVAL_ROD, TVAL_WAND, TVAL_STAFF})
# The sink of the tidy's sale (item_reservation, never_dispose.SINK_COMMANDS).
SINK = "home-full-sale"


def _capacity() -> int:
    from hengbot import home_cap
    return home_cap.HOME_CAPACITY


def kind(item: Any) -> tuple:
    return (item.tval, item.sval)


def _same_kind(item: Any) -> Any:
    return lambda stack: kind(stack) == kind(item) and getattr(stack, "count", 0) > 0


def carry_target(policy: Any, snapshot: Any, item: Any) -> int:
    """The units of ``item``'s kind the pack keeps: the retention (policy_home
    ``_retention_reservation``, the one authority every stash and sale asks) of the carried stacks
    of the kind and of the Home's stock as if it were carried too."""
    same = _same_kind(item)
    carried = sum(policy._retention_reservation(snapshot, stack)
                  for stack in snapshot.inventory if same(stack))
    home = sum(stack.count for stack in policy._home_knowledge_items if same(stack))
    if home <= 0:
        return carried
    probe_item = replace(item, slot="home-surplus", count=home)
    probe = replace(snapshot, inventory=(*snapshot.inventory, probe_item))
    return carried + policy._retention_reservation(probe, probe_item)


def _carried_name(policy: Any, snapshot: Any, row: Any) -> bool:
    """A carried stack shows the row's name (``_item_signature``: the name with its inscription):
    taken out, the row is not told from it.  Its take is addressed by the name (the Home errand
    takes the last row of the name, so a row of the name that piles onto the carried stack is
    taken instead), the sale's ware is the first stack of the name (item_fate ``relief_ware``:
    the carried stack, the retention's) and both answer the same ``@`` tag.  n1-a life-546
    2026-12-07: 9 of the 19 rows of Potions of Speed were inscribed {@2} like the carried 10."""
    signature = policy._item_signature(row)
    return any(policy._item_signature(stack) == signature for stack in snapshot.inventory)


def shortfall_only(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` (a stack of ``snapshot``'s pack, or a Home row probed into it) is retained only
    for the pack's shortfall: a part of it, and a second stack like it after it nothing.

    The retention allocates the kind's carry target in pack order (policy_home
    ``_retention_reservation``), so a pack short of its target reserves the shortfall from the
    first stack past the carried ones and none from the next; a kind whose retention holds each
    stack (the Potion of Resistance's 10 a stack) reserves from the second too."""
    reserved = policy._retention_reservation(snapshot, item)
    if reserved <= 0 or reserved >= item.count:
        return False
    second = replace(item, slot=f"{item.slot}-second")
    probe = replace(snapshot, inventory=(*snapshot.inventory, second))
    return policy._retention_reservation(probe, second) == 0


def _pack_wants(policy: Any, snapshot: Any, row: Any) -> bool:
    """Taken out, the row would be kept carried (its retention, as the sale's admission reads it
    after the take: policy_home ``_home_full_sell_taken_key`` skips a reserved ware
    ``sale-item-now-reserved``) for more than the pack's shortfall: the kind's retention holds
    each stack (the Potion of Resistance's 10 a stack), or the shortfall takes the whole row.

    The pack's shortfall alone bars no row: the kind's Home keep (``keep_amount``, at least three
    carry targets) holds the pack's restock, and the taken row is released from it
    (``released``).  n1-a life-546 2026-12-07 23:01: the pack carried 7 of its 10 Potions of
    Speed, the 3 short were reserved from every probed row, and none of the 19 rows was shed."""
    probe_item = replace(row, slot="home-surplus")
    probe = replace(snapshot, inventory=(*snapshot.inventory, probe_item))
    return (policy._retention_reservation(probe, probe_item) > 0
            and not shortfall_only(policy, probe, probe_item))


def restock_take(policy: Any, snapshot: Any, probe: Any, item: Any) -> bool:
    """A Home row past its kind's keep (``past_keep``) that the retention reserves only for the
    pack's shortfall (``shortfall_only`` on ``probe``, the pack with the row): the relief may
    choose it, and its take is released from the shortfall (``release``).  So are the own realm's
    spare third and fourth books the cash sale takes (``spare_book_part``)."""
    return (spare_book_part(policy, snapshot, item)
            or (past_keep(policy, snapshot, item) and shortfall_only(policy, probe, item)))


def spare_book_units(policy: Any, snapshot: Any, item: Any) -> int:
    """The copies of ``item``'s Home row past the kind's keep (``keep_amount``: ``BOOK_SPARES``), for
    the third and fourth books of the character's own realms; 0 for anything else.

    A part of the row: the retention keeps a copy of any stack it is asked about, so the whole row
    never read as surplus, however many copies it held.  n1-b life-476 2026-12-30: 12 of
    [カオス魔導] (cost 25,000) and 29 of [秘術大全] at Home while it scavenged 1F with 93 gold.  A row
    named like a carried stack is left alone (``_carried_name``: the take is addressed by name)."""
    from hengbot import realm_spell_book
    if (not policy._home_knowledge_current or not policy._is_high_value_book(item)
            or not realm_spell_book.own_book(policy, snapshot, item)
            or _carried_name(policy, snapshot, item)):
        return 0
    keep = keep_amount(policy, snapshot, item)
    if keep is None:
        return 0
    home = sum(stack.count for stack in policy._home_knowledge_items if _same_kind(item)(stack))
    return max(0, min(item.count, home - keep))


def spare_book_part(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` (a Home row's probe, its count the units to sell) lies wholly past the keep of its
    kind's spare books (``spare_book_units``)."""
    return 0 < item.count <= spare_book_units(policy, snapshot, item)


def release(policy: Any, snapshot: Any, relief: Any, signature: Any) -> None:
    """Release the relief's chosen supply row ``signature`` from the pack's shortfall: the carried
    stacks of its sale identity now (their display signatures) stay the retention's, any other
    carried stack of the identity -- the taken row, under any sale tag -- is not (``released``)."""
    identity = policy._sale_signature_identity(signature)
    relief.restock_released[signature] = tuple(sorted(
        {policy._item_signature(item) for item in snapshot.inventory
         if policy._sale_item_identity(item) == identity}))


def released(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` is the relief's current supply ware released from the pack's shortfall
    (``release``): a stack of ``snapshot``'s pack (no probe of a Home row) of the ware's sale
    identity that none of the stacks carried before its take shows.  Its retention is 0
    (policy_home ``_retention_reservation_detail``), as it was for a pack at its carry target: the
    whole row is sold, and the pack's restock is the kept rows' (``keep_amount``)."""
    relief = relief_of(policy)
    if relief is None or relief.sale is None or not relief.restock_released:
        return False
    before = relief.restock_released.get(relief.sale[0])
    return (before is not None
            and policy._sale_item_identity(item) == policy._sale_signature_identity(relief.sale[0])
            and policy._item_signature(item) not in before
            and any(stack.slot == item.slot for stack in snapshot.inventory)
            and str(item.slot).isalpha())


def excluded(policy: Any, snapshot: Any, item: Any) -> bool:
    """Never shed whatever the count (supervisor 2026-12-07's hard exclusions): equipment and
    artifacts, an unidentified item, what never_dispose refuses or the inscription protects for
    the sale (``sink_refused``), the Potions of Restore Mana (owner 2026-11-20), and what the
    disposal gate holds (item_fate ``held``: a quest's piece, a plan's reservation, a kept
    supply)."""
    from hengbot import item_fate
    from hengbot.never_dispose import sink_refused
    if (item.is_artifact or (item.is_equipment and not item.is_ammo) or item.is_ammo
            or not item.known or not getattr(item, "aware", True)
            or (item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_MANA)
            or sink_refused(snapshot, item, SINK)):
        return True
    probe = replace(item, slot=item_fate.HOME_STOCK_SLOT)
    return item_fate.held(policy, snapshot, probe, "home-visit", SINK)


def keep_amount(policy: Any, snapshot: Any, item: Any) -> int | None:
    """The units of ``item``'s kind the Home keeps; None: the kind has no keep (never shed here).

    * consumables (potions, scrolls, food, flasks): max(99, 3 x the carry target);
    * the character's own realm books: ``BOOK_SPARES`` copies (realm_spell_book ``own_book``);
    * rods, wands and staves of a kind the pack carries: ``DEVICE_SPARES``.
    Ammunition keeps its own rule (item_fate ``_surplus_ammo``: 99 rounds of the worn launcher's).
    """
    from hengbot import realm_spell_book
    if excluded(policy, snapshot, item):
        return None
    if item.tval in CONSUMABLE_TVALS:
        return max(CONSUMABLE_FLOOR, CONSUMABLE_CARRIES * carry_target(policy, snapshot, item))
    if realm_spell_book.own_book(policy, snapshot, item):
        return BOOK_SPARES
    if item.tval in DEVICE_TVALS and any(_same_kind(item)(stack) for stack in snapshot.inventory):
        return DEVICE_SPARES
    return None


def surplus_rows(policy: Any, snapshot: Any) -> dict:
    """``{kind: [Home rows past the keep]}`` of the current census: rows whose whole stack lies
    past the kind's keep (largest stacks kept first, so the fewest rows hold the keep)."""
    if not policy._home_knowledge_current:
        return {}
    census = policy._home_knowledge_items
    return decision_memo(policy, "home-supply-surplus", snapshot, (id(census), len(census)),
                         lambda: _surplus_rows(policy, snapshot, census))


def _surplus_rows(policy: Any, snapshot: Any, census: tuple) -> dict:
    by_kind: dict = {}
    for stack in census:
        if getattr(stack, "count", 0) > 0:
            by_kind.setdefault(kind(stack), []).append(stack)
    found = {}
    for stacks in by_kind.values():
        if len(stacks) < 2:
            continue  # One row: shedding part of it frees no row.
        keep = keep_amount(policy, snapshot, stacks[0])
        if keep is None:
            continue
        left = sum(stack.count for stack in stacks) - keep
        rows = []
        # The smallest stacks go first: each frees a whole row for the fewest units.
        for stack in sorted(stacks, key=lambda stack: stack.count):
            if (stack.count <= left and not excluded(policy, snapshot, stack)
                    and policy._sale_tag_bindable(stack)
                    and not _carried_name(policy, snapshot, stack)
                    and not _pack_wants(policy, snapshot, stack)):
                rows.append(stack)
                left -= stack.count
        if rows:
            found[kind(stacks[0])] = rows
    return found


def window_open(policy: Any, snapshot: Any) -> bool:
    """The Home is nearly full (``BEGIN_MARGIN``), or the tidy that began so is still above its
    floor (``FLOOR_MARGIN``): the Home does not become a target of the shedding once it has room."""
    from hengbot import home_cap
    count = home_cap.stock_count(policy, snapshot)
    if count is None:
        return False
    relief = relief_of(policy)
    if relief is not None and relief.cap and relief.supply:
        return count >= _capacity() - FLOOR_MARGIN
    return count >= _capacity() - BEGIN_MARGIN


def past_keep(policy: Any, snapshot: Any, item: Any) -> bool:
    """A Home row (or its probe: the row under another ``slot``) lies wholly past its kind's keep
    (``surplus_rows``)."""
    rows = surplus_rows(policy, snapshot).get(kind(item), ())
    return any(replace(row, slot=item.slot) == item for row in rows)


def sheds(policy: Any, snapshot: Any, item: Any) -> bool:
    """A Home row the cap tidy sells as supply surplus now."""
    return window_open(policy, snapshot) and past_keep(policy, snapshot, item)


def take_fits(policy: Any, snapshot: Any, item: Any) -> bool:
    """The tidy may take a supply row it sheds while the load after the take loses no speed
    (overweight_departure ``tolerated_weight``, player-speed.cpp:43-51), as the round trip of a
    pack at its reserve does (home_cap, 2026-12-01): the row is sold at the next store, a batch of
    one (home_cap ``batch_grows`` stops on the overweight pack).  A row of 99 potions weighs
    39.6 lb; n1-a life-546 carried 172.5 lb of a 185.0 lb limit (221.9 lb tolerated)."""
    return sheds(policy, snapshot, item) and sale_load_fits(policy, snapshot, item)


def sale_load_fits(policy: Any, snapshot: Any, item: Any) -> bool:
    """The load with the whole row ``item`` taken, until its sale at the next store, loses no speed
    (``take_fits``; the cash sale's supply rows, home_cash_sale ``wares``)."""
    from hengbot import overweight_departure
    limit = policy._inventory_weight_limit(snapshot)
    if limit is None:
        return True
    load = policy._inventory_weight(snapshot) + max(0, item.weight) * max(1, item.count)
    return load <= overweight_departure.tolerated_weight(limit)


def shed_rank(policy: Any, snapshot: Any, item: Any) -> int:
    """The kinds that free the most rows go first (supervisor 2026-12-07): minus the kind's rows."""
    return -len(surplus_rows(policy, snapshot).get(kind(item), ()))


def begins_with(policy: Any, snapshot: Any) -> bool:
    """The cap tidy beginning now may shed supplies: the Home is nearly full and holds surplus."""
    from hengbot import home_cap
    count = home_cap.stock_count(policy, snapshot)
    return (count is not None and count >= _capacity() - BEGIN_MARGIN
            and bool(surplus_rows(policy, snapshot)))
