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
    """The staple's charges: a wand stack's pval is the stack's total."""
    staple = staple_food(snapshot)
    return max(0, staple.charges) if staple is not None else 0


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
    """
    if isinstance(item, StoreItem):
        return False
    staple = staple_food(snapshot)
    if staple is None or staple_charges(snapshot) >= MANA_FOOD_CHARGE_TARGET:
        return False
    def food(candidate) -> bool:
        return (candidate.known and candidate.is_wand_staff and candidate.charges > 0
                and not is_staple_food(candidate) and not awaiting_absorption(policy, candidate))
    if not food(item):
        return False
    lacking = MANA_FOOD_CHARGE_TARGET - staple_charges(snapshot)
    before = 0
    for candidate in snapshot.inventory:
        if candidate is item or candidate.slot == item.slot:
            return before < lacking
        if food(candidate):
            before += max(0, candidate.charges)
    return False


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
    count (D25).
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
        return is_staple_food(item)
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
