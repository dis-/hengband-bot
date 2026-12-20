"""Which wands and staffs a zombie Magic-Eater counts and eats as food.

Owner 2026-10-30: 「序盤はなんでも食べて良い。謎の魔法棒が属性攻撃に強く優秀なので、
これを確保してからは主食とする。減ったら塔でチャージする。」

* Before a Wand of Wonder is carried, every wand or staff is food except
  what the Magic-Eater still has to absorb: the Magic Missile wand (O3,
  ``magic_eater.absorb_key``) and the staff sequence's Identify / Detect
  Treasure staffs until their power is absorbed (``me_staff_sequence``).
* Once an identified Wand of Wonder is carried it is the staple: the only
  device the food count credits, the one eaten, never surplus.  Its flags
  (IGNORE_ACID/ELEC/FIRE/COLD) keep it from elemental inventory damage, so
  one device is enough where the ledger otherwise wants two.
"""
from hengbot import magic_absorption, me_power_success
from hengbot.model import InventoryItem, Snapshot, StoreItem, TVAL_ROD, TVAL_STAFF, TVAL_WAND
from hengbot.policy_constants import FOOD_TYPE_MANA, MANA_FOOD_CHARGE_TARGET

PLAYER_CLASS_MAGIC_EATER = 16
SV_STAFF_NOTHING = 32
SV_WAND_MAGIC_MISSILE = 15  # sv-definition/sv-wand-types.h
SV_WAND_WONDER = 24         # sv-definition/sv-wand-types.h; lib/edit id 292
# Owner 2026-10-30: 「謎の魔法棒は2本あれば十分なので無制限に買い足さないこと」.
WONDER_HOLD_LIMIT = 2


def power_command_refused(snapshot) -> bool:
    """The game refuses the ``m`` command on this board, and no turn passes.

    Berserk shows on the board (input-key-processor.cpp, every class but the
    Berserker: 「狂戦士化していて頭が回らない！」; n1-c life-125 and life-143).  A
    worn item's known NO_MAGIC refuses it on every board
    (me_power_success.worn_anti_magic; n1-b life-407 wore ☆『天豹』 {[魔} on Castle
    64F and asked again each turn).  A NO_MAGIC dungeon refuses it, and its
    Powerful Activation ``U``, on every board there (magic_absorption
    ``refused_here``: the dungeon's static flag or the absorption message seen
    there; n1-e life-004 posted ``UCg`` 81 times in the Anti-magic cave).  An
    unknown anti-magic curse refuses it too and the board does not say so; the
    menu walk then reports the refusal it saw (me_menu.command_ends), so the
    next decision does not ask again on the board that answer left.
    """
    return ("berserk" in (snapshot.player.status_bar or ())
            or me_power_success.worn_anti_magic(snapshot)
            or magic_absorption.refused_here(snapshot)
            or getattr(snapshot, "magic_eater_command_refused", False))


def is_absorption_device(class_id: int, item: InventoryItem | StoreItem) -> bool:
    """Identified devices the Magic-Eater can absorb.

    Mirrors import_magic_device's kind/identification rules.  This is the
    absorbable kind, not the food rule: ``is_mana_food_ware`` decides which of
    them is eaten (owner 2026-10-30).
    """
    return (
        class_id == PLAYER_CLASS_MAGIC_EATER
        and item.known
        and item.tval in {TVAL_WAND, TVAL_STAFF, TVAL_ROD}
        and (item.tval, item.sval) != (TVAL_STAFF, SV_STAFF_NOTHING)
    )


def is_staple_food(item: InventoryItem | StoreItem) -> bool:
    """An identified Wand of Wonder (謎の魔法棒)."""
    return item.tval == TVAL_WAND and item.sval == SV_WAND_WONDER and item.known


def wonder_held(policy, snapshot: Snapshot) -> int:
    """Wands of Wonder held: the pack (staple stack included) and Home."""
    home = getattr(policy, "_home_knowledge_items", ()) or ()
    return sum(max(1, item.count) for item in (*snapshot.inventory, *home)
               if item.tval == TVAL_WAND and item.sval == SV_WAND_WONDER and item.aware)


def wonder_purchase_room(policy, snapshot: Snapshot) -> int:
    """How many more Wands of Wonder may be bought (never past two held; three while the
    character prepares the 99F/100F expeditions, owner 2026-11-21 「謎の魔法棒を銘を分けて3本持って
    食料とする」, finale_prep.FOOD_WANDS)."""
    from hengbot import angband_finale, finale_prep  # import cycle
    limit = (max(WONDER_HOLD_LIMIT, finale_prep.FOOD_WANDS) if angband_finale.preparing(snapshot)
             else WONDER_HOLD_LIMIT)
    return max(0, limit - wonder_held(policy, snapshot))


def staple_food(snapshot: Snapshot) -> InventoryItem | None:
    """The zombie Magic-Eater's carried staple, charged or not."""
    player = snapshot.player
    if player.class_id != PLAYER_CLASS_MAGIC_EATER or player.food_type != FOOD_TYPE_MANA:
        return None
    return max((item for item in snapshot.inventory if is_staple_food(item)),
               key=lambda item: item.charges, default=None)


def staple_charges(snapshot: Snapshot) -> int:
    """The carried staple food's charges: every Wand of Wonder stack's (a stack's pval is its
    total), not the most charged stack's.

    The finale's food step splits the staple into inscribed stacks (finale_prep ``_food_key``,
    owner 2026-11-21 「謎の魔法棒を銘を分けて3本持って食料とする」); each is the same food.  n1-d
    life-015 2026-12-20 23:37:44 (bot-aff89baa7): two split wands of 19 charges read as 19 against
    the departure's 21 (15 and the Zul trip's 6), the shops had no Wand of Wonder, and the town end
    stopped on town:blocked:survival:food_ready with 38 charges carried."""
    if staple_food(snapshot) is None:
        return 0
    return sum(max(0, item.charges) for item in snapshot.inventory if is_staple_food(item))


def staple_needs_recharge(snapshot: Snapshot) -> bool:
    """The carried staple alone no longer meets the departure food requirement.

    「減ったら塔でチャージする」.  One charge is +5000 food (cmd-eat.cpp
    exe_eat_charge_of_magic_device), and the supply ledger requires
    MANA_FOOD_CHARGE_TARGET charges to depart; below it the staple is the
    food shortage, and the Tower of Sorcery's recharge-all (a wand refills to
    its base 24 charges per wand) is what closes it.
    """
    return (staple_food(snapshot) is not None
            and staple_charges(snapshot) < MANA_FOOD_CHARGE_TARGET)


def drained_staple_food(policy, snapshot: Snapshot, item) -> bool:
    """A carried charged device the drained staple leaves as the food.

    ``_find_edible`` eats one when the staple is empty (owner 2026-11-12
    「食べられる代替の食料も持っている」); while the staple's charges are below the
    departure food, these devices are kept up to the charges it lacks (n1-c
    life-205 2026-11-13 00:11: the identified サンダー・ボールの魔法棒 (10) and
    光の杖 (15) were sold at the Magic shop as surplus a moment later).

    A shelf ware (``StoreItem``) is no carried device: the rule keeps what the
    pack already holds and buys nothing.  The purchase side agrees: once a
    staple is carried only the staple is food to buy (``is_mana_food_ware``).
    n1-b life-411 2026-11-19 22:14 (Lv50, staple at 0 charges) crashed here on
    the Magic shop's 岩石溶解の魔法棒 (12): the shop selector asked
    ``item_use_route.surplus`` of the ware and ``food`` read ``is_wand_staff``,
    which a ``StoreItem`` lacks.

    A zombie Magic-Eater carrying no staple at all reads as a drained one: its
    food is the charged devices ``_find_edible`` eats (``mana_food_devices``,
    the same devices ``edible_beside_staple`` names), kept up to the whole
    departure food.  Owner 2026-10-31 answer 2 「食料を先にする」: until the
    staple is held the food rule stands, absorption waiting or not.  n1-e
    life-016 2026-12-17 12:26: a thief stole the 謎の魔法棒 (22回分) in town; the
    food purchases (悪臭雲の魔法棒 928, アイテム感知の杖 341, 軽傷の治癒の杖 807)
    were each absorbed on the Yeek Cave 1F a few boards later (``absorb_candidate``
    asked only this rule, which then needed a staple), and the town end stopped
    with 20 gold on town:blocked:survival:food_ready.
    """
    if isinstance(item, StoreItem):
        return False
    staple = staple_food(snapshot)
    if staple is None:
        player = snapshot.player
        from hengbot.class_roles import casts_absorbed_powers
        if not casts_absorbed_powers(player.class_id) or player.food_type != FOOD_TYPE_MANA:
            return False
    elif staple_charges(snapshot) >= MANA_FOOD_CHARGE_TARGET:
        return False
    if not edible_beside_staple(policy, item):
        return False
    lacking = MANA_FOOD_CHARGE_TARGET - staple_charges(snapshot)
    before = 0
    for candidate in snapshot.inventory:
        if candidate is item or candidate.slot == item.slot:
            return before < lacking
        if edible_beside_staple(policy, candidate):
            before += max(0, candidate.charges)
    return False


def edible_beside_staple(policy, item) -> bool:
    """A known charged wand or staff that ``_find_edible`` eats beside a drained staple: not a
    Wand of Wonder and not one the Magic-Eater still has to absorb (``awaiting_absorption``).

    The one definition the eater (policy_supply ``_find_edible``), the food kept from absorption,
    sale and deposit (``drained_staple_food``) and, in the substitute state, the food count and
    the purchase (``staple_substitute_state``) share.  A shelf row (``StoreItem``) reads its
    charges as the store page shows them."""
    charges = max(item.charges, getattr(item, "pval", 0)) if isinstance(item, StoreItem) else item.charges
    return (item.known and item.tval in {TVAL_WAND, TVAL_STAFF} and charges > 0
            and not is_staple_food(item) and not awaiting_absorption(policy, item))


def staple_substitute_state(policy, snapshot: Snapshot) -> bool:
    """The staple is short of the departure food and the Tower's recharge is out of reach.

    Supervisor 2026-12-14 (owner's 2026-12-02 delegation; owner 2026-11-12 「食べられる代替の
    食料も持っている」 accepts the substitute food): while a carried Wand of Wonder holds fewer
    than MANA_FOOD_CHARGE_TARGET charges and the gold does not pay the Tower
    (me_staff_sequence ``tower_recharge_affordable``), the food count credits the carried
    devices ``edible_beside_staple`` names and the Magic shop sells them as food
    (``is_mana_food_ware``, ``staple_substitute_purchase``).  Once the gold pays the Tower,
    「減ったら塔でチャージする」 is the answer again and the substitutes are ordinary devices.
    n1-e life-012 2026-12-14 22:43: ten empty Wands of Wonder, 1045 gold against a 6000-gold
    recharge, a normal stomach, and the departure stopped on town:blocked:survival:food_ready
    (Device charges for food 0/15, no-actionable-supplier).

    The Tower's price reads the supply ledger, whose food count asks this state again: inside
    that probe the staple alone is the food (the expedition prices no food beside the staple,
    me_staff_sequence ``supply_cost``).
    """
    if (staple_food(snapshot) is None or staple_charges(snapshot) >= MANA_FOOD_CHARGE_TARGET
            or getattr(policy, "_staple_substitute_probe", False)):
        return False
    from hengbot import me_staff_sequence  # import cycle

    policy._staple_substitute_probe = True
    try:
        return not me_staff_sequence.tower_recharge_affordable(policy, snapshot)
    finally:
        policy._staple_substitute_probe = False


def staple_surplus_for_sale(policy, snapshot: Snapshot, item) -> bool:
    """The carried staple stack's Wands of Wonder past WONDER_HOLD_LIMIT go on sale.

    Owner 2026-10-30 「謎の魔法棒は2本あれば十分」: the retention keeps two of the staple stack
    (policy_home ``mana-food:staple``) and a picked-up third is surplus, but the Magic shop's
    device sale (policy_shop ``_find_device_sale``) skips the food reserve's slot, which is the
    staple's, so the surplus of a stack never left.  In ``staple_substitute_state`` with the stack
    empty (no charge goes with the wands sold) the surplus is sold: the Tower then recharges two
    wands, not the whole stack.  n1-e life-012 2026-12-14: ten empty wands, the Tower's recharge
    6000 gold where two cost 1200.
    """
    staple = staple_food(snapshot)
    return (staple is not None and item.slot == staple.slot and is_staple_food(item)
            and item.charges <= 0 and item.count > WONDER_HOLD_LIMIT
            and staple_substitute_state(policy, snapshot))


def _substitute_ware(snapshot: Snapshot, item: StoreItem) -> bool:
    """A shelf substitute the purchase takes: no Staff of Identify unless weak (``_find_edible``
    eats it only then, or above IDENTIFY_CHARGE_FLOOR, which the count never credits)."""
    from hengbot.model import SV_STAFF_IDENTIFY

    return (snapshot.player.food_state in {"weak", "fainting"}
            or not (item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY))


def _unit_charges(item: StoreItem) -> int:
    """Charges one bought unit brings: a staff's pval is each staff's, a wand stack's the total."""
    charges = max(item.charges, item.pval)
    return charges // max(1, item.count) if item.tval == TVAL_WAND else charges


def staple_substitute_purchase(policy, snapshot: Snapshot, candidates, lacking: int):
    """The shelf substitute bought next in ``staple_substitute_state``, one unit at a time.

    ``candidates`` are the food wares the caller admits (``is_mana_food_ware``, its excluded
    classes and budget).  The purse pays one unit (item_reservation.purchase_funded).  The
    cheapest unit that alone brings the ``lacking`` charges; when none does, the most charges
    per gold.  n1-e life-012 2026-12-14 22:43 (1045 gold, 15 lacking): the 965-gold パニック・
    モンスターの魔法棒 (15回分), not the 579-gold staff whose 8 charges would leave the rest
    unaffordable."""
    from hengbot import item_reservation  # import cycle

    funded = [item for item in candidates
              if not is_staple_food(item) and edible_beside_staple(policy, item)
              and _substitute_ware(snapshot, item)
              and item_reservation.purchase_funded(policy, snapshot, item, 1)]
    whole = [item for item in funded if _unit_charges(item) >= lacking]
    if whole:
        return min(whole, key=lambda item: (item.price, item.tval, item.sval, item.letter))
    return max(funded, key=lambda item: (_unit_charges(item) / max(1, item.price), -item.price),
               default=None)


def awaiting_absorption(policy, item: InventoryItem | StoreItem) -> bool:
    from hengbot import me_capability, me_staff_sequence

    if item.tval == TVAL_WAND and item.sval == SV_WAND_MAGIC_MISSILE:
        return True
    return (me_staff_sequence.is_sequence_staff(item, policy)
            and not me_capability.absorbed(policy, "staff", item.sval))


def is_mana_food_ware(policy, snapshot: Snapshot, item: InventoryItem | StoreItem) -> bool:
    """A wand or staff whose charges the food count may credit.

    The purchase, supplier and Home-stock predicates share this with
    ``mana_food_devices``, so a device bought as food always moves the food
    count (D25).  With a staple carried only the staple is food, but in
    ``staple_substitute_state`` the devices ``edible_beside_staple`` names are
    food as well (a shelf Staff of Identify only when weak, ``_substitute_ware``).
    """
    if item.tval not in {TVAL_WAND, TVAL_STAFF}:
        return False
    if snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER:
        return True
    if (isinstance(item, StoreItem) and is_staple_food(item)
            and wonder_purchase_room(policy, snapshot) <= 0):
        # A shelf Wand of Wonder past the two held is never food to buy.
        return False
    if staple_food(snapshot) is not None:
        if is_staple_food(item):
            return True
        # The substitute state: the devices the drained staple's eater eats are food too.
        return (staple_substitute_state(policy, snapshot) and edible_beside_staple(policy, item)
                and (not isinstance(item, StoreItem) or _substitute_ware(snapshot, item)))
    return not awaiting_absorption(policy, item)


def drained_staple_relief(policy, snapshot: Snapshot) -> StoreItem | None:
    """The shelf device a hungry zombie buys when its staple is drained and the Tower is out of reach.

    「減ったら塔でチャージする」 stays the staple's answer whenever the gold pays the Tower
    (me_staff_sequence.tower_feeds_staple).  When it does not, ``_find_edible`` already eats a
    carried charged device beside the drained staple (owner 2026-11-12 「食べられる代替の食料も
    持っている」), so the hunger buys one such device: the cheapest charged wand or staff on the
    Magic shop's page that the purse pays (item_reservation.purchase_funded) and that
    ``_find_edible`` would eat on this board (no Wand of Wonder past the hold limit, no staff
    still to be absorbed, an Identify staff only when weak, as ``_find_edible`` reads them).
    n1-e life-012 2026-12-14 20:00: a Unicorn's UN_POWER kick emptied the 10-wand staple (239
    charges) on 49F; the Tower's recharge of ten wands (6000 gold) was out of reach of 1919 gold,
    the shelf sold a 339-gold 透明物体感知の杖 (10回分), and the override waited under
    town:blocked:survival-mana-no-charges.
    """
    from hengbot import item_reservation, me_staff_sequence  # import cycle
    from hengbot.model import STORE_MAGIC, SV_STAFF_IDENTIFY

    store = snapshot.store
    staple = staple_food(snapshot)
    if (store is None or store.store_type != STORE_MAGIC or staple is None
            or staple.charges > 0 or not snapshot.player.hungry
            or me_staff_sequence.tower_feeds_staple(policy, snapshot)):
        return None
    weak = snapshot.player.food_state in {"weak", "fainting"}
    candidates = [
        item for item in store.items
        if item.tval in {TVAL_WAND, TVAL_STAFF} and item.known
        and max(item.charges, item.pval) > 0
        and not is_staple_food(item)
        and not awaiting_absorption(policy, item)
        and (weak or not (item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY))
        and item_reservation.purchase_funded(policy, snapshot, item, 1)
    ]
    return min(candidates, key=lambda item: (item.price, item.tval, item.sval), default=None)


def mana_food_devices(policy, snapshot: Snapshot) -> list[InventoryItem]:
    """Known charged food stock."""
    return [
        item for item in snapshot.inventory
        if item.known and item.is_wand_staff and item.charges > 0
        and is_mana_food_ware(policy, snapshot, item)
    ]
