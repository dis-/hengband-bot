"""The Healing-family potions a gate ahead counts are a reserve the ordinary rules do not spend.

Owner 2026-12-03 (verbatim): 「n1-cのプレイタイムを考えると体力回復の在庫がないのは解決するべき問題で
ある」.  Supervisor 2026-12-03 (healing-reserve-1203, DECISIONS.md): the Potions of Healing (and
*Healing*) that the next needed gate counts -- the finale's owned carry (angband_finale ``CARRY``:
Healing 30, *Healing* 15, owner 2026-11-20 answer 2) while the character prepares, the next fixed
quest's ``heal_potions`` (its force, the count its entry and supplies read) -- are not drunk by an
ordinary rule (the low-HP walk gate, the in-fight heal, the blindness or poison cure) while the
stock owned is at or below that count.  On those boards the cheaper means answer first: the
absorbed Healing (the staff's, else the rod's, me_capability's ``reliable`` cast rows; owner
2026-11-09 「即死の危険がないときは薬より優先する」 of Q25, here for every ordinary heal), the
absorbed Cure Light Wounds and the cheap cure potion for blindness, else the rule goes on as it does
without a potion (rest, fight, the owner's 2026-10-03 teleport or recall).  The emergency
ladder's heal-before-the-escape (policy_combat ``_emergency_item``, its ``lethal`` reads a heavy
loss below the walk line too) asks the same, its escape answering when no absorbed Healing does;
its blind or confused cure (absorbed first already), the unseen-attacker relocation and the
escape's sustain heal still drink, and a board where the instant death holds (threat_tiers
``instant_death``: the next action's p95 reaches the HP) opens the reserve to every rule: then it
is the way to survive the turn.  Quest floors keep their own budgets (quest_entry_supply, the
plans' heal lines).

n1-c life-228 (zombie Magic-Eater Lv50, HP 915-1028, Angband 82-95F), 2026-12-01 22:40 - 12-03 14:54
(game turns 7.0M - 42.4M): 151 Healing bought (9.4M gold, each at the Black Market only, its price
growing 1% a game day from 3,903 to 206,583), 59 picked up, 211 lost in the dungeon (about 13 of
them broken), none sold and none at the Home; the stock owned never passed 7 of the 30.  The ten
quaffs of 2026-12-03 11:10-15:00 were all ordinary: six heals at HP 514-687/990 (three with nothing
in view), four blindness cures after its own *Destruction*, each with the absorbed staff of Healing
(12/12 at 86%), the rod of Healing (97%) and the absorbed Cure Light Wounds (55/57) unused.  Six
of them came at 82-88F before the recall depth reached 95F (the finale's count not yet asked);
the four after it are tests/test_healing_reserve_1203_recorded.py's boards.

``withheld`` is the one answer the ordinary rules ask; ``gate`` is the one count, read from the
gates' own tables (no second ledger).
"""
from __future__ import annotations

from hengbot import angband_finale
from hengbot.model import SV_POTION_HEALING, SV_POTION_STAR_HEALING, TVAL_POTION

# The kinds a gate counts (the finale's carry rows of the Healing family; a quest force's
# ``heal_potions`` kinds, quest_strategies ``heal_potion_svals``).  Life has no gate.
RESERVE_KINDS = frozenset({(TVAL_POTION, SV_POTION_HEALING), (TVAL_POTION, SV_POTION_STAR_HEALING)})
ABSORBED_HEAL_REASON = "reserve:absorbed-heal"


def _kind(item) -> tuple:
    return getattr(item, "tval", None), getattr(item, "sval", None)


def _on_quest_floor(policy, snapshot) -> bool:
    """A quest floor: its plan and its budget own the heals (quest_entry_supply)."""
    if snapshot.in_town:
        return False
    return bool(snapshot.floor_key[2]) or policy._active_fixed_quest_id(snapshot) is not None \
        or policy._active_kill_quest_id(snapshot) is not None


def _quest_gate(policy, snapshot, kind) -> int:
    """The next fixed quest's ``heal_potions`` when ``kind`` counts toward it (its approved
    force, the count its entry, purchases and retention read), else 0."""
    from hengbot.quest_strategies import heal_potion_svals  # import cycle at load
    head = policy._fixed_quest_head(snapshot)
    profile = None if head is None else policy.approved_quest_strategy(head.id)
    if profile is None:
        return 0
    force = policy._strategy_force_for_snapshot(snapshot, profile)
    if kind[1] not in heal_potion_svals(force):
        return 0
    return max(0, int(force.get("heal_potions", 0) or 0))


def gate(policy, snapshot, kind) -> int:
    """The count of ``kind`` the next needed gate asks: the finale's carry while the character
    prepares (angband_finale ``carry_counts``), the next fixed quest's heal potions; the larger."""
    if kind not in RESERVE_KINDS:
        return 0
    finale = angband_finale.carry_counts(snapshot).get(kind, 0) if angband_finale.preparing(snapshot) else 0
    return max(finale, _quest_gate(policy, snapshot, kind))


def owned(policy, snapshot, kind) -> int:
    """The pack's and the Home's ``kind`` (angband_finale ``owned``: the census, current or kept)."""
    return angband_finale.owned(policy, snapshot, kind)


def withheld(policy, snapshot, item) -> bool:
    """An ordinary rule may not drink this unit: a reserve kind whose stock owned is at or below
    the gate's count (one drunk would leave it short), off a quest floor, and no instant death on
    this board (then it is the way to survive the turn)."""
    kind = _kind(item)
    if item is None or kind not in RESERVE_KINDS or not getattr(item, "aware", True):
        return False
    if _on_quest_floor(policy, snapshot):
        return False
    target = gate(policy, snapshot, kind)
    if target <= 0 or owned(policy, snapshot, kind) > target:
        return False
    from hengbot import threat_tiers  # import cycle at load
    return not threat_tiers.instant_death(policy, snapshot).holds


def absorbed_heal_key(policy, snapshot, item, reason: str = ABSORBED_HEAL_REASON) -> str | None:
    """The absorbed power cast in place of ``item`` (me_capability's ``cast`` rows for its kind: the
    staff's Healing, else the rod's, each ``reliable``), blind too (the ``m`` command refuses
    confusion only, cmd-magiceat.cpp:463), with ``reason`` + the cast suffix; else None."""
    from hengbot import me_absorbed_substitutes, me_capability  # import cycle at load
    if item is None:
        return None
    for row in me_capability.cast_rows(policy, snapshot, _kind(item)):
        key = me_absorbed_substitutes.cast(policy, snapshot, row.power, reason, blind_ok=True)
        if key is not None:
            return key
    return None

