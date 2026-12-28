"""The Healing-family potions: the cheaper means first always, and a reserve the ordinary rules do
not spend while a gate ahead counts it.

Owner 2026-12-03 (verbatim): 「n1-cのプレイタイムを考えると体力回復の在庫がないのは解決するべき問題で
ある」.  Supervisor 2026-12-03 (healing-reserve-1203, DECISIONS.md, two rules):

(a) Cheaper means first, at any depth and with no count (``prefer_cheaper``): an ordinary rule
    (the low-HP walk gate, the in-fight heal, the emergency ladder's heal-before-the-escape, the
    blindness cure) about to drink a Potion of Healing or *Healing* casts the absorbed Healing
    first (the staff's, else the rod's, me_capability's ``reliable`` cast rows; owner 2026-11-09
    「即死の危険がないときは薬より優先する」 of Q25, here for every ordinary heal).  The cheaper
    cures of blindness (the absorbed Cure Light Wounds, the Cure Critical Wounds potion) do not go
    before it here: the owner's 2026-11-04 「体力が減っているand盲目の状態では致命傷の治癒より
    体力回復の薬を優先」 (n1-a life-474) keeps the heavy loss's Healing; they answer under (b).
(b) The count reserve (``withheld``): while the stock owned is at or below the next needed gate's
    count, the ordinary rule does not drink it at all (it goes on as without a potion: rest, fight,
    the owner's 2026-10-03 teleport or recall; for blindness the absorbed Cure Light Wounds and the
    Cure Critical Wounds potion cure in its place).  The gate is the finale's carry (angband_finale
    ``CARRY``: Healing 30, *Healing* 15, owner 2026-11-20 answer 2, a missing Healing counted as one
    more *Healing*: ``covered_counts``) for a Magic-Eater whose
    finale is not won (the Serpent's quest not done) while it prepares (the 95F recall depth) or
    stands on a 50F+ floor (deep_admission ``verdict``'s ``deep``, the 50F+ rules' one boundary),
    and the next fixed quest's ``heal_potions`` (its force, the count its entry and supplies
    read); the larger.

Neither holds where the instant death does (threat_tiers ``instant_death``: the next action's p95
reaches the HP; then the potion is the way to survive the turn), nor where a loss that goes on
would kill within a few more (ongoing_damage ``lethal``, 2026-12-05), nor on a quest floor (its plan's
own budget, quest_entry_supply and the plans' heal lines).  The emergency ladder's blind or
confused cure (absorbed first already), the unseen-attacker relocation and the escape's sustain
heal are not ordinary and still drink.

n1-c life-228 (zombie Magic-Eater Lv50, HP 915-1028, Angband 82-95F), 2026-12-01 22:40 - 12-03 14:54
(game turns 7.0M - 42.4M): 151 Healing bought (9.4M gold, each at the Black Market only, its price
growing 1% a game day from 3,903 to 206,583), 59 picked up, 211 lost in the dungeon (about 13 of
them broken), none sold and none at the Home; the stock owned never passed 7 of the 30.  The ten
quaffs of 2026-12-03 11:10-15:00 were all ordinary: six heals at HP 514-687/990 (three with nothing
in view), four blindness cures after its own *Destruction*, each with the absorbed staff of Healing
(12/12 at 86%), the rod of Healing (97%) and the absorbed Cure Light Wounds (55/57) unused; six
of them at 82-88F before the 95F preparation (tests/test_healing_reserve_1203_recorded.py).

(c) The Potion of Resistance is under the same (b) once a Mana Storm finale is near (coordinator
    2026-12-25: the carry's kinds bought for the finale are not drunk by the ordinary exploration
    below the carry count): its gate is the finale's carry (angband_finale ``CARRY``, 20) for the
    ``SPELL`` style alone; a Magic-Eater's and a quest's count do not hold it.  Its ordinary
    drinkers ask ``withheld``: resist_potion (``key`` / ``ladder_key`` / ``drink_key``, and
    ``quaff_key`` for amberite_curse), the supply fight and its plan (threat_projection
    ``_resistance_after``), destruction_staff_guard, oneshot_breath.  Withheld, each goes on as
    without the potion.  n1-a life-550 (Lv50, recall 95F), 2026-12-25 00:31-05:07: 19 drunk by
    these rules, 4 of the 20 owned, 467 bought in the life.

``answer`` is the one call of the ordinary rules; ``gate`` is the one count, read from the gates'
own tables (no second ledger).
"""
from __future__ import annotations

from hengbot import angband_finale, deep_admission, finale_style
from hengbot.model import (SV_POTION_HEALING, SV_POTION_RESISTANCE, SV_POTION_STAR_HEALING,
                           TVAL_POTION)

# The kinds a gate counts (the finale's carry rows of the Healing family; a quest force's
# ``heal_potions`` kinds, quest_strategies ``heal_potion_svals``).  Life has no gate.
HEALING_KINDS = frozenset({(TVAL_POTION, SV_POTION_HEALING), (TVAL_POTION, SV_POTION_STAR_HEALING)})
# The Potion of Resistance: the Mana Storm finale's carry alone (rule (c)).
RESISTANCE = (TVAL_POTION, SV_POTION_RESISTANCE)
RESERVE_KINDS = HEALING_KINDS | {RESISTANCE}
ABSORBED_HEAL_REASON = "reserve:absorbed-heal"
# The Serpent of Chaos's quest (angband_finale ``FINALE``'s 100F row): done, the finale is won.
_SERPENT_QUEST = angband_finale.FINALE[max(angband_finale.FINALE_DEPTHS)][0]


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


def finale_won(snapshot) -> bool:
    """The Serpent of Chaos's quest is done (angband_finale ``DONE_STATUSES``)."""
    quest = snapshot.quests.get(_SERPENT_QUEST)
    return quest is not None and quest.status in angband_finale.DONE_STATUSES


def finale_reserve(snapshot, policy=None) -> bool:
    """The finale's carry is the gate: a Magic-Eater whose finale is not won, preparing (the 95F
    recall depth) or on a 50F+ floor (deep_admission ``verdict(..., "stand").deep``); a Mana Storm
    Chaos Warrior (finale_style ``SPELL``) only once its finale is near (spell_finale
    ``reserve_due``: the spell learned, the fourth book owned, the 95F recall depth reached;
    coordinator 2026-12-16: before that it fights in melee with no absorbed heal and drinks as
    before)."""
    if finale_style.spell(snapshot) and not finale_won(snapshot):
        from hengbot import spell_finale  # import cycle
        return policy is not None and spell_finale.reserve_due(policy, snapshot)
    if not finale_style.device(snapshot) or finale_won(snapshot):
        return False
    return angband_finale.preparing(snapshot) or (not snapshot.in_town and deep_admission.verdict(
        snapshot.floor_key[0], snapshot.dungeon_level, "stand").deep)


def gate(policy, snapshot, kind) -> int:
    """The count of ``kind`` the next needed gate asks: the finale's carry (``finale_reserve``,
    angband_finale ``covered_counts``: the *Healing* standing for missing Healing are held as the
    finale's too, coordinator 2026-12-27), the next fixed quest's heal potions; the larger."""
    if kind not in RESERVE_KINDS or (kind == RESISTANCE and not finale_style.spell(snapshot)):
        return 0
    finale = (angband_finale.covered_counts(policy, snapshot).get(kind, 0)
              if finale_reserve(snapshot, policy) else 0)
    return finale if kind == RESISTANCE else max(finale, _quest_gate(policy, snapshot, kind))


def owned(policy, snapshot, kind) -> int:
    """The pack's and the Home's ``kind`` (angband_finale ``owned``: the census, current or kept)."""
    return angband_finale.owned(policy, snapshot, kind)


def prefer_cheaper(policy, snapshot, item) -> bool:
    """Rule (a): an ordinary rule about to drink this unit asks the cheaper means first -- a
    Healing-family kind, off a quest floor, and no instant death on this board."""
    kind = _kind(item)
    if item is None or kind not in RESERVE_KINDS or not getattr(item, "aware", True):
        return False
    if _on_quest_floor(policy, snapshot):
        return False
    from hengbot import ongoing_damage, threat_tiers  # import cycle at load
    # A loss that goes on and would kill within ongoing_damage.LETHAL_LOSSES more is the same
    # board for the potion: n1-b life-429 (Angband 89F, 2026-12-05) kept its 8 Healing (gate 30)
    # on the deep lava from HP 393 to death.
    return not (threat_tiers.instant_death(policy, snapshot).holds
                or ongoing_damage.lethal(policy, snapshot))


def withheld(policy, snapshot, item) -> bool:
    """Rule (b): an ordinary rule may not drink this unit at all -- the stock owned is at or below
    the gate's count (one drunk would leave it short) and (a)'s board holds (no quest floor, no
    instant death).  The counts are read first: every plan of a fight asks this."""
    if item is None:
        return False
    target = gate(policy, snapshot, _kind(item))
    return (target > 0 and owned(policy, snapshot, _kind(item)) <= target
            and prefer_cheaper(policy, snapshot, item))


def drinkable(policy, snapshot, sval: int) -> int:
    """The carried potions of ``sval`` a fight may count and drink: those ``withheld`` lets go one
    after another, i.e. every one where the reserve does not hold, else the stock owned above the
    gate's count.  The supply fight's plan (threat_projection ``_heal_doses``) reads it: withheld,
    the plan goes on as without the potion.  (On the 即死 board, where the fight would drink its dose,
    the reserve gives way, but the escape answers there first.)

    n1-c life-253 (zombie Magic-Eater Lv40, Angband 74F, 2026-12-28): 10 Healing owned of the
    finale's 30, none drinkable, and the plan won only by counting four of them (T2), so the bot
    meleed 『サウロンのロ』 instead of the T1 answer."""
    carried = policy._exact_potion_count(snapshot, sval)
    potion = policy._find_exact_potion(snapshot, sval) if carried else None
    if potion is None:
        return 0
    kind = _kind(potion)
    target = gate(policy, snapshot, kind)
    above = owned(policy, snapshot, kind) - target
    if target <= 0 or above >= carried or not prefer_cheaper(policy, snapshot, potion):
        return carried
    return max(0, above)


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


def answer(policy, snapshot, item) -> tuple[str | None, object | None]:
    """The ordinary heal's one call: (the absorbed cast to send, None) under rule (a) when one is
    castable; else (None, None) under rule (b); else (None, ``item``), the potion still drunk."""
    if item is None or not prefer_cheaper(policy, snapshot, item):
        return None, item
    if (cast := absorbed_heal_key(policy, snapshot, item)) is not None:
        return cast, None
    return None, None if withheld(policy, snapshot, item) else item
