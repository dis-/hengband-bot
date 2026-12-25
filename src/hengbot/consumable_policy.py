"""The owner's potion and scroll table (owner 2026-11-02).

The owner filled one row per potion (tval 75) and scroll (tval 70) kind
(``consumable_policy.json``, copied from the owner's form
consumable-policy-20261102.json, then changed only by the owner's later answers,
named at ``USE_OWNED_ELSEWHERE``): ``buy`` 「購入する」, ``carry`` 「拾って持ち
歩く」, ``home`` 「拾って自宅に片付ける」, ``use`` 「拾って使う（飲む・読む）」 and
``discard`` 「捨てる」.  Owner answer the same day: 「要求がある時は買う」 -- the
``buy`` flag rules the ordinary (discretionary) purchases only; a requirement
(quest required_force, the mining kit, the departure supplies, a drained stat,
a curse) still buys a kind without the flag.

Only an identified kind (``item.aware``: the sval is meaningful) is looked up;
an unknown flavour keeps today's handling.

Who acts on a row:
 * ``discretionary_buy``: the optional purchase owners (the Black Market
   buy-outs, the launcher enchant scrolls) buy only a kind with ``buy``; the
   requirement rungs do not ask.
 * ``reserve_buy``: a named reserve (``RESERVES``) is a requirement over the
   table: its owner buys the kind without ``buy`` (the Temple's *Remove
   Curse* reserve, policy_shop._star_remove_curse_reserve_purchase_needed).
 * ``discarded``: policy_helpers._junk_class's ``table-discard`` class, so the
   existing junk paths (junk_destroy_now in the dungeon, the town junk rungs)
   destroy a carried one -- unless a requirement reserves it (the junk class's
   own retention / procurement gates).  It is also the full-pack disposable
   kind set (policy_helpers._is_disposable_item); an identified potion or
   scroll is no longer low-level sale stock (「捨てる」, not sold).
 * ``shelved_at_home``: policy_home._home_deposit_candidate deposits a ``home``
   kind that has no ``carry`` flag on the Home visit, unless
   ``carry_required`` names a requirement that reads it from the pack.
 * ``DRINK_AT_ONCE`` / ``read_on_sight``: a ``use`` kind is used when safe:
   potions by the drinker their ``DRINK_AT_ONCE`` row names, wherever they are
   (a Home copy is taken out), scrolls by ``use_now_key`` on the dungeon's
   safe decision (junk_destroy_now.safe).  ``USE_OWNED_ELSEWHERE`` and
   ``USE_UNSUPPORTED`` name the ``use`` kinds used otherwise or not at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path

from hengbot import best_case_gear, quest_optional_carry
from hengbot.model import (
    RESTORE_POTION_SVAL_BY_STAT, STAT_NAMES, SV_POTION_AUGMENTATION, SV_POTION_EXPERIENCE,
    SV_POTION_INC_CHR, SV_POTION_INC_CON, SV_POTION_INC_DEX, SV_POTION_INC_INT, SV_POTION_INC_STR,
    SV_POTION_INC_WIS, SV_POTION_RESISTANCE, SV_POTION_RESTORE_EXP,
    SV_POTION_SELF_KNOWLEDGE, SV_POTION_STAR_ENLIGHTENMENT,
    SV_SCROLL_ENCHANT_WEAPON_TO_DAM, SV_SCROLL_ENCHANT_WEAPON_TO_HIT, SV_SCROLL_MAPPING,
    SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_IDENTIFY, SV_SCROLL_STAR_REMOVE_CURSE,
    TVAL_POTION, TVAL_SCROLL, item_requires_full_identification,
)

TABLE = Path(__file__).with_name("consumable_policy.json")
FLAGS = ("buy", "carry", "home", "use", "discard")
KINDS = {TVAL_POTION: "potion", TVAL_SCROLL: "scroll"}

# ``use`` kinds another owner already uses, with its own condition.
USE_OWNED_ELSEWHERE = {
    # policy_equipment._town_enchant_launcher_key: read on the worn launcher.
    (TVAL_SCROLL, SV_SCROLL_ENCHANT_WEAPON_TO_HIT): "launcher-enchant",
    (TVAL_SCROLL, SV_SCROLL_ENCHANT_WEAPON_TO_DAM): "launcher-enchant",
    # Owner 2026-11-05 「拾ったら即座に読む」 (the form said 「捨てる」):
    # area_mapping.picked_up_scroll_key, whose read counts as a map.
    (TVAL_SCROLL, SV_SCROLL_MAPPING): "area-mapping",
    # Owner 2026-11-05 「危ない敵と戦う時に飲む」 (the form left ``use`` off): resist_potion.key.
    (TVAL_POTION, SV_POTION_RESISTANCE): "resist-potion",
}
# ``use`` kinds the bot cannot use yet (open questions for the owner): the
# enchant scrolls whose target item no rule chooses (Enchant Armour, *Enchant
# Armour*, *Enchant Weapon*).  The Potions of Self Knowledge and
# *Enlightenment* (owner 2026-11-13 「自己分析の薬を飲む処理が効いてない」) are
# drunk like the stat potions: the self-knowledge viewer they open
# (view/display-self-info.cpp) is closed by the input executor
# (ScreenKind.SELF_KNOWLEDGE_PAGE / SELF_KNOWLEDGE_FINAL).
USE_UNSUPPORTED = {
    (TVAL_SCROLL, 16): "enchant-target",          # Enchant Armour
    (TVAL_SCROLL, 20): "enchant-target",          # *Enchant Armour*
    (TVAL_SCROLL, 21): "enchant-target",          # *Enchant Weapon*
}


# Reserves the owner orders over the table's ``buy`` flag.  2026-11-02 21h
# 「戦士では1枚取り置く。魔道具術師で解呪の杖を取り込み済なら買わない。」: one
# *Remove Curse* kept at Home; an absorbed power that replaces the scroll
# (me_capability.REPLACES) still waives it at the reserve's owner.
RESERVES = {
    (TVAL_SCROLL, SV_SCROLL_STAR_REMOVE_CURSE): "star-remove-curse-reserve",
}


@dataclass(frozen=True)
class Consumable:
    tval: int
    sval: int
    names: tuple          # (ja, en) as the owner's form shows them
    buy: bool
    carry: bool
    home: bool
    use: bool
    discard: bool

    @property
    def kind(self) -> tuple[int, int]:
        return self.tval, self.sval


@lru_cache(maxsize=1)
def consumables() -> dict:
    """(tval, sval) -> Consumable, as the owner filled the table."""
    rows = json.loads(TABLE.read_text(encoding="utf-8"))["items"]
    return {(row["tval"], row["sval"]): Consumable(
        row["tval"], row["sval"], (row["name"], row["en"]),
        *(bool(row[flag]) for flag in FLAGS)) for row in rows}


def row(item) -> Consumable | None:
    """The table row of an identified potion or scroll (pack or shelf)."""
    if item.tval not in KINDS or not getattr(item, "aware", True):
        return None
    return consumables().get((item.tval, item.sval))


def discretionary_buy(kind: tuple[int, int]) -> bool:
    """「購入する」: an optional purchase owner may buy this kind.

    Kinds outside the table (devices, food, equipment) are not ruled here.
    """
    entry = consumables().get(kind)
    return entry is None or entry.buy


def reserve_buy(kind: tuple[int, int]) -> bool:
    """A reserve owner may buy this kind: a named reserve, or 「購入する」."""
    return kind in RESERVES or discretionary_buy(kind)


def discarded(item) -> bool:
    """「捨てる」: an identified kind the character never keeps."""
    entry = row(item)
    return entry is not None and entry.discard


def shelved_at_home(item) -> bool:
    """「拾って自宅に片付ける」 without 「拾って持ち歩く」."""
    entry = row(item)
    return entry is not None and entry.home and not entry.carry


def quaffed_on_sight(item) -> bool:
    """A ``DRINK_AT_ONCE`` potion of the stat-gain quaff (policy._stat_gain_quaff_key)."""
    entry = drink_row(item)
    return entry is not None and entry.drinker == STAT_GAIN_QUAFF


def read_on_sight(item) -> bool:
    """A ``use`` scroll read on the first safe dungeon decision."""
    entry = row(item)
    return (entry is not None and entry.use and item.tval == TVAL_SCROLL
            and entry.kind not in USE_OWNED_ELSEWHERE
            and entry.kind not in USE_UNSUPPORTED)


def carry_required(policy, snapshot, item) -> bool:
    """A requirement reads this ``home`` kind from the pack (it stays carried).

    The retention authority (``_retention_surplus``) already keeps what the
    supply ledger, the *Destruction* gate and the *Remove Curse* reserve hold;
    these are the reads that happen right after the purchase or withdrawal.
    """
    if item.tval == TVAL_SCROLL and item.sval in {
            SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE}:
        return (policy._required_remove_curse_kind(snapshot) is not None
                or policy._has_normal_remove_curse_target(snapshot))
    if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY:
        # A carried or worn item still owes its *Identify*.
        return (policy._identification_need == "full"
                or policy._full_identification_purchase_wanted()
                or any(other.known and not other.fully_known
                       and item_requires_full_identification(other)
                       and not best_case_gear.sold_unread(policy, other)
                       for other in (*snapshot.inventory, *snapshot.equipment)))
    if policy.quest_potion_carried_for_strategy(snapshot, item):
        return True
    from hengbot import angband_finale, reset_recall  # import cycle (restore_mana_target)
    if reset_recall.is_reset_recall(item) and reset_recall.wanted(policy, snapshot):
        # Owner 2026-11-21 「フロア・リセットの巻物があれば使って95Fに戻す」 (reset_recall).
        return True
    if angband_finale.carry_target(policy, snapshot, item):
        # Owner 2026-11-20: the finale's *Healing* and Restore Mana are carried.
        return True
    if quest_optional_carry.retained(policy, snapshot, item) > 0:
        return True
    if item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_EXP:
        return bool(snapshot.player.exp_drained)
    if item.tval == TVAL_POTION:
        from hengbot import casting_stat_drain  # supervisor 2026-12-05: the Magic-Eater's reserve
        return (casting_stat_drain.retained_count(snapshot, item) > 0
                or any(RESTORE_POTION_SVAL_BY_STAT.get(stat) == item.sval
                       for stat in snapshot.player.drained_stats))
    return False


@dataclass
class _ReadWatch:
    """The last ``use`` read: a stack whose count did not drop was refused."""
    signature: tuple | None = None
    count: int = 0
    floor_key: tuple | None = None
    refused: set = None


def _watch(policy) -> _ReadWatch:
    watch = policy.__dict__.get("_consumable_read_watch")
    if watch is None:
        watch = policy.__dict__["_consumable_read_watch"] = _ReadWatch(refused=set())
    return watch


def read_allowed(policy, snapshot, item) -> bool:
    """This read may be sent (and is now watched), or the game refused the last one."""
    watch = _watch(policy)
    if watch.floor_key != snapshot.floor_key:
        watch.refused.clear()
    signature = policy._item_signature(item)
    if (signature == watch.signature and item.count >= watch.count
            and snapshot.floor_key == watch.floor_key):
        # The game refused the read (no light to read by, ...): this
        # floor does not ask again.
        watch.refused.add(signature)
    if signature in watch.refused:
        return False
    watch.signature, watch.count, watch.floor_key = (
        signature, item.count, snapshot.floor_key)
    return True


def use_now_key(policy, snapshot) -> str | None:
    """Read one carried ``use`` scroll when it is safe, or None."""
    from hengbot.junk_destroy_now import safe

    if not safe(policy, snapshot):
        return None
    watch = _watch(policy)
    for item in snapshot.inventory:
        if not read_on_sight(item) or not read_allowed(policy, snapshot, item):
            continue
        policy.last_reason = "consumable:read-on-sight"
        return policy._read_key(snapshot, item)
    watch.signature = None
    return None


STAT_GAIN_QUAFF = "stat-gain-quaff"


@dataclass(frozen=True)
class Drink:
    """A 「拾って使う」 potion drunk as soon as it is safe, wherever it is."""
    # The stats it raises (status/base-status.cpp do_inc_stat); () -- it always does something.
    raises: tuple[str, ...] = ()
    # Its quaff owner.  ``STAT_GAIN_QUAFF`` (policy._stat_gain_quaff_key) drinks a carried
    # one on the dungeon's and the town's safe decisions, the retention keeps it whole and
    # a Home copy is taken out for it (``home_potions_to_drink``).
    drinker: str = STAT_GAIN_QUAFF

# The "drink at once" potions, one row per kind.  Owner 2026-11-13 「自宅に器用さの薬、耐久力の
# 薬など即飲む指示にした薬が蓄積されている。調査して改善。」 and 「*啓蒙*の薬を飲んでいない件を調査。
# 知能と賢さの基礎値が上がるのですぐに飲みたいし、そのように設定したはずである」: never shelved,
# and a Home copy is taken out and drunk.  A stat potion does nothing once every stat it raises
# is at the character's maximum and not drained (inc_stat: stat_cur >= stat_max_max; do_inc_stat
# restores a drained one first): it is then surplus (item_use_route), sold or destroyed.
DRINK_AT_ONCE = {
    (TVAL_POTION, SV_POTION_INC_STR): Drink(("str",)),
    (TVAL_POTION, SV_POTION_INC_INT): Drink(("int",)),
    (TVAL_POTION, SV_POTION_INC_WIS): Drink(("wis",)),
    (TVAL_POTION, SV_POTION_INC_DEX): Drink(("dex",)),
    (TVAL_POTION, SV_POTION_INC_CON): Drink(("con",)),
    (TVAL_POTION, SV_POTION_INC_CHR): Drink(("chr",)),
    (TVAL_POTION, SV_POTION_AUGMENTATION): Drink(STAT_NAMES),   # quaff-effects.cpp augmentation
    # star_enlightenment also maps the level and shows the self-knowledge.
    (TVAL_POTION, SV_POTION_STAR_ENLIGHTENMENT): Drink(),
    (TVAL_POTION, SV_POTION_SELF_KNOWLEDGE): Drink(),
    # The drained wait (owner 2026-09-22): policy_shop._experience_potion_quaff_key drinks
    # Restore Life Levels first; policy_shop._queue_home_experience_potion takes the Home copy.
    (TVAL_POTION, SV_POTION_EXPERIENCE): Drink(drinker="experience-quaff"),
}


def drink_row(item) -> Drink | None:
    """The ``DRINK_AT_ONCE`` row of an identified 「拾って使う」 potion (pack or shelf)."""
    entry = row(item)
    if entry is None or not entry.use:
        return None
    return DRINK_AT_ONCE.get(entry.kind)


def does_something(snapshot, item) -> bool:
    """Drinking it now changes the character: a stat it raises is below the maximum or drained."""
    entry = drink_row(item)
    if entry is None or not entry.raises:
        return entry is not None
    player = snapshot.player
    return any(stat not in player.stats_at_max or stat in player.drained_stats
               for stat in entry.raises)


def drunk_now(snapshot, item) -> bool:
    """A potion the stat-gain quaff drinks: the retention keeps it whole, Home gives it back."""
    entry = drink_row(item)
    return (entry is not None and entry.drinker == STAT_GAIN_QUAFF
            and does_something(snapshot, item))


def home_potions_to_drink(policy, snapshot) -> list:
    """The known Home stacks of the potions ``drunk_now`` to take out now, catalogue order.

    In town, with the Home listing current, no hostile in view and none carried (the
    carried ones are drunk first); each stack is taken whole, and the stat-gain quaff
    drinks them once the takes are done.
    """
    if not snapshot.in_town or not policy._home_knowledge_current:
        return []
    if policy._physical_hostiles(snapshot):
        return []
    if any(drunk_now(snapshot, item) for item in snapshot.inventory):
        return []
    deferred = getattr(policy, "_deferred_home_items", ())
    return [item for item in policy._home_knowledge_items[:policy._home_knowledge_valid_before]
            if item.count > 0 and drunk_now(snapshot, item)
            and policy._item_signature(item) not in deferred]
