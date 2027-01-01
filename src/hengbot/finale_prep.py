"""The 99F/100F preparation phase: one owner of the switch from the 95F exploration (owner 2026-11-21).

Owner 2026-11-21 (verbatim, LOCKED): 「99Fに挑む要件を満たしたら専用の準備フェイズを作って準備して。
変に既存の仕組みを使おうとして破綻しているように見える」, and the answer to its question 1:
「キー操作だけ既存の着け替えの処理に任せる」.  Questions 2 and 3 as proposed: one "cap lifted" mark
carries the carry counts, the weight allowance and the dedicated ranking from the phase's end to the
next town; back in town the phase is entered again when the requirements still hold, else the 95F
exploration goes on; a phase stopped in the middle of the swap returns to the ordinary play, whose
optimizer restores the ordinary gear.

The phase replaces the arrival-only switch latch (angband_finale's former ``Memory.switching`` /
``decided``), the read-only search run beside every town optimization and the readiness latch the
cap read (``Memory.ready``).  Every reader of the finale's carry, weight, ranking and cap asks this
module (``carrying``, ``dedicated_order``, ``lifted``), so the transition has one owner.

The steps, each with its done-check, measured on every town board (``observe``); the phase's own
keys come from ``town_key`` (the objectives ladder, before the ordinary town work):

``home``      entered on a town board with the supplies owned (angband_finale ``supplied``: the
              pack and the Home census, current or kept from the last visit), no equipment swap
              under way and no recall counting down.  Reads the Home (``~9``, no game time) unless
              its census is current; done when it is.  The supplies are counted again on that
              census (``home:supplies-not-owned`` stops a phase whose kept census was stale).
``check``     done when the read-only search over the owned gear in the finale's rank (policy_equipment
              ``_angband_finale_feasibility``, run only in this step) chose a set meeting every
              equipment condition (``set_missing``: speed after the weight, the resistances,
              telepathy, resist curse, resist blindness or light, the *Destruction* means of that
              set: the absorbed power unless the set wears a NO_MAGIC).  The search needs the
              character's calibration: without one the step asks its owner for the dump
              (``_check_calibration``), or stops as ``check:calibration-unacquirable:<why>``.
              A set whose supplies are not owned gives way to the one the phase entered for
              (``_keep_entry_set``), else the phase goes back to idle (``_lift_to_buy``).
``ammo``      owner 2026-11-23 「魔道具術師は決戦で矢は撃たない。全て自宅に預ける。」: every carried
              ammunition stack is deposited at the Home through the ordinary deposit route (the
              carry target is 0 from here: angband_finale ``no_ammunition``; the town need
              ``deposit`` routes the visit there while this step runs: ``ammo_routed``).  Done when
              the pack holds no ammunition (then ``tidy`` when the supplies' room is short, else
              ``supplies``); a deposit the Home refused stops the phase as
              ``ammo:deposit-refused``.
``tidy``      the pack's room (supervisor 2026-12-05, for the melee finale; coordinator 2026-12-26,
              for every style by one rule): the supplies step
              takes new kinds into the pack one stack at a time, each beside the town's pack
              reserve (town_pack_budget ``home_take_fits``).  With too few free slots for them
              (``room_short``) the pack stacks the expedition does not use (``releases``: finale_use
              ``claim`` names no user of the stack, and no departure supply row
              needs it) go to the Home through the ordinary deposit (the need ``deposit``:
              ``tidy_routed``; policy_home ``_find_home_deposit`` takes ``tidy_releases``), only
              as many as the Home can hold (merging into a Home stack, else into its free stacks
              under the game's 240); too few of them, the restore potions follow (finale_use
              ``SPARED``).  Done when the room is there, or nothing more can go.  Still
              short then (too few such stacks, a full Home, a deposit the Home refused), the
              lowest-priority supply stays at Home (angband_finale ``LOWEST_SUPPLY``, ``left_out``),
              the others may use the town's reserve (``reserve_use``), and the phase goes on
              (coordinator 2027-01-02).
``supplies``  takes the finale's counts out of the Home, one stack at a time (a Home errand of the
              phase's own purpose, routed by the need ``CATEGORY``; a census another Home take or
              deposit dropped is read again first, and a stack whose slot that take left
              unaddressed is filed for the errand's own read); the carry holds from here
              (angband_finale ``carry_target``: nothing deposits them again).  Done when the pack
              holds every count (``readiness``'s ``carried``, the Scrolls of Recharging of a race
              that eats device charges among them: owner 2026-11-26) and no swap is under way.
``loadout``   the worn loadout's search runs in the finale's rank with the supplies carried; its
              chosen set is the phase's target, fixed here (``fix_target``).
``swap``      the equipment transaction composes the keys toward the fixed target only (every
              other owned piece is out of its search: ``excluded_ids``); done when the worn set is
              the target, no transaction is left and the board meets every condition.
``recall``    the cap is lifted (``lifted``): the town's Word of Recall toward Angband is read past
              95F, the small-floor option first (angband_finale ``small_floor_key``); done when the
              recall counts down.
``done``      the expedition: the mark holds until the next town board.

No equipment swap starts while a step before ``swap`` runs (``holds_swap``), and the
phase enters ``home`` and ``loadout`` only with no swap under way: the order of the worn loadout's search never
changes under a swap (n1-b life-411 2026-11-20 22:29-22:32: a swap through Home failed half done
when the order changed mid-visit).  A step that cannot complete stops the phase with a named reason
(``stopped``): the visit goes on as the 95F exploration (no cap lift), and the next town visit may
enter again.  A supply short that a shop or the Black Market sells is no stop: the phase goes back to
idle and the ordinary preparation buys it (``_lift_to_buy``).  The departure's read of the recall while a step before ``recall`` runs stops the phase
(``departure_reached``): the town had nothing left to do for that step.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hengbot import ability_sources, finale_style

IDLE = "idle"
HOME = "home"
CHECK = "check"
AMMO = "ammo"
TIDY = "tidy"
SUPPLIES = "supplies"
FOOD = "food"
LOADOUT = "loadout"
SWAP = "swap"
RECALL = "recall"
DONE = "done"
STOPPED = "stopped"
STEPS = (HOME, CHECK, AMMO, TIDY, SUPPLIES, FOOD, LOADOUT, SWAP, RECALL)
# The steps that bring the Home deposits or takes of their own: new work for the Home, which the
# passes of the visit's earlier work say nothing of (policy_town ``_release_home_pass_bound``).
HOME_WORK = (AMMO, TIDY, SUPPLIES)

# Decisions a step may take before it stops the phase (a step that makes no progress for this
# long will not finish this visit).
STEP_LIMIT = {HOME: 60, CHECK: 80, AMMO: 300, TIDY: 200, SUPPLIES: 400, FOOD: 200, LOADOUT: 80, SWAP: 600,
              RECALL: 300}

# Owner 2026-11-21 (verbatim, LOCKED) 「99F 100Fでは謎の魔法棒を銘を分けて3本持って食料とする」: a MANA
# race (the Zombie: wand and staff charges are its food, cmd-item/cmd-eat.cpp:153) carries three
# Wands of Wonder, each its own stack under its own inscription, so a monster's UN_POWER blow
# (monster-attack/monster-eating.cpp process_un_power: one pack stack's charges at a time) leaves
# two (n1-b life-411 2026-11-21 100F: its one stack of six was drained to 0).  Two stacks merge
# when one of them is uninscribed (stack_force_notes, system/item/item-entity.cpp:1146-1150), so
# the step splits one off on the town floor: a stack is inscribed, one wand of it dropped (it keeps
# the inscription), the pack's stack inscribed anew, the dropped one picked up.
FOOD_WANDS = 3
FOOD_LABELS = ("@E1", "@E2", "@E3", "@E4", "@E5", "@E6")
FOOD_REASON = "finale-prep:food"

STATE = "_finale_prep"
PURPOSE = "finale-prep-supplies"   # the Home errand of the supplies step
CATEGORY = "finale-prep-home"      # its town need (home-first, never blocking a departure)
HOME_REASON = "finale-prep:read-home"


@dataclass
class Phase:
    step: str = IDLE
    since: int = 0                      # the decision sequence the step began
    target: frozenset | None = None     # the dedicated set's item signatures (``fix_target``)
    lifted: bool = False                # the cap lifted: carry, weight, ranking until the next town
    stopped: str | None = None          # the named reason of a stopped phase
    in_town: bool | None = None         # the last board's side (None: no board yet)
    log: list = field(default_factory=list)  # [(sequence, step, note)] of this visit
    food_dropped: str | None = None     # the food step's wand on the floor: its inscription
    packed: bool = False                # the pack made its room: the ordinary carry stays at Home
    entry: object | None = None         # the set the phase entered for; past the check, if kept (``_keep_entry_set``)
    left: tuple = ()                    # the supply kinds the pack has no room for (``left_out``)


def phase(policy) -> Phase:
    held = getattr(policy, STATE, None)
    if held is None:
        held = Phase()
        setattr(policy, STATE, held)
    return held


# The finale's carry a process restarted on a 99F/100F floor reads as the expedition's: the
# ordinary play carries neither potion (consumable_policy: they go to the Home), so two of either
# are the expedition's (``expedition_evident``).
RESTART_EVIDENCE = 2


def expedition_evident(policy, snapshot) -> bool:
    """A board of the finale's expedition, read from the game alone (a fresh process): a
    Magic-Eater of the 95F exploration on Angband 99F/100F whose quest is still TAKEN, carrying
    the finale's Restore Mana or *Healing* (``RESTART_EVIDENCE``)."""
    from hengbot import angband_finale
    if not (angband_finale.preparing(snapshot) and angband_finale.on_finale_floor(snapshot)
            and not angband_finale.quest_done(snapshot)):
        return False
    return any(angband_finale.carried(snapshot, kind) >= RESTART_EVIDENCE
               for kind in (angband_finale.RESTORE_MANA, angband_finale.STAR_HEALING))


def _go(policy, held: Phase, step: str, note: str = "") -> None:
    held.step, held.since = step, policy._decision_sequence
    held.log.append((policy._decision_sequence, step, note))
    if step in HOME_WORK:
        # n1-a life-550 2027-01-02: three Home passes before the phase had blocked the Home for the
        # visit, and the tidy's deposits waited on a route no plan would take.
        policy._release_home_pass_bound()


def _stop(policy, held: Phase, reason: str) -> None:
    held.stopped = reason
    held.lifted = held.packed = False
    held.target, held.left = None, ()
    errand = policy._home_errand
    if errand.request is not None and errand.request.purpose == PURPOSE:
        errand.cancel_unposted()
    _go(policy, held, STOPPED, reason)


def _lift_to_buy(policy, held: Phase, names, note: str) -> bool:
    """The supplies ``names`` are not owned and a shop or the Black Market sells each: the phase goes
    back to idle instead of stopping (coordinator 2026-12-27).  The ordinary preparation buys them
    within its gold or dives for it (finale_hold), and the phase enters again once they are owned.
    A stop held the town while Angband's recall was refused (``finale-prep-stopped``: n1-a life-550
    2026-12-27 03:52:08).  False (the caller's named stop) for a supply no shop sells, or one the
    readiness counts as owned."""
    from hengbot import angband_finale, finale_hold
    short = angband_finale.unowned(angband_finale.memory(policy).report or {})
    sold = finale_hold.TOWN_SUPPLIES | finale_hold.BLACK_MARKET_SUPPLIES
    if not names or not set(names) <= sold & set(short):
        return False
    log = held.log
    _reset(held)
    held.log = log
    held.log.append((policy._decision_sequence, IDLE, f"{note}:{','.join(names)}"))
    return True


def _supplies_short(policy, snapshot) -> list:
    """The rows unowned on ``snapshot`` now.  The decision's own report (``observe``) is measured
    before the Home's list drops a stack just taken out, which it then counts twice."""
    from hengbot import angband_finale
    held = angband_finale.memory(policy)
    held.report = angband_finale.readiness(policy, snapshot)
    return angband_finale.unowned(held.report)


def _keep_entry_set(policy, snapshot, held: Phase):
    """The set the phase entered for (``Phase.entry``), made the phase's set again: the supplies are
    owned for it and not for the one the check step's search chose.  None when a piece is no longer
    owned or a condition is unmet.  The loadout step's search is over its pieces (``excluded_ids``).

    The supplies and the gear are one set's (DECISIONS.md 2026-12-27).  n1-a life-550 2027-01-01
    20:23:34: the phase entered for a set of 430 MP failing 9% (plan 15 Restore Mana, 15 owned); the
    check's search chose one of 428 MP failing 12% (plan 16), nothing asked the supplies again, and
    the supplies step took all 15 and stopped as ``supplies:not-at-home:75-40``."""
    from hengbot import angband_finale
    from hengbot.finale_owned_answer import kept_set
    entry = kept_set(held.entry, policy._equipment_catalog.items)
    if entry is None or set_missing(policy, snapshot, entry.loadout, entry.metrics):
        return None
    policy._angband_finale_feasibility = None
    memory = angband_finale.memory(policy)
    memory.owned_best, memory.owned_source = entry, "kept"
    return entry


def _reset(held: Phase) -> None:
    held.step, held.since, held.target, held.lifted, held.stopped = IDLE, 0, None, False, None
    held.packed, held.left = False, ()
    held.log = []
    held.food_dropped = None


# -- the readers ---------------------------------------------------------------------

def carrying(policy) -> bool:
    """The finale's carry and weight allowance hold: the phase reached its supplies, or the cap is
    lifted for the expedition."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and (held.lifted or held.step in (SUPPLIES, FOOD, LOADOUT, SWAP,
                                                                   RECALL, DONE)))


# The steps from the ammunition's deposit on (with the expedition's mark): no ammunition is carried.
AMMO_BARRED_STEPS = (AMMO, SUPPLIES, FOOD, LOADOUT, SWAP, RECALL, DONE)


def ammo_barred(policy) -> bool:
    """Owner 2026-11-23 「魔道具術師は決戦で矢は撃たない。全て自宅に預ける。」: the phase reached its
    ammunition step, or the cap is lifted for the expedition (angband_finale ``no_ammunition``)."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and (held.lifted or held.step in AMMO_BARRED_STEPS))


def carried_ammo(snapshot) -> list:
    """The pack's ammunition stacks (shots, arrows, bolts), whatever launcher they fit."""
    return [item for item in snapshot.inventory if item.is_ammo and item.count > 0]


def ammo_refused(policy, snapshot) -> bool:
    """The Home refused a carried ammunition stack's deposit this visit (policy_home
    ``_home_deposit_key``: ``_home_rejected_deposits``, ``_home_deposit_abandoned``)."""
    rejected = policy._home_rejected_deposits
    return bool(policy._home_deposit_abandoned or any(
        policy._item_signature(item) in rejected for item in carried_ammo(snapshot)))


def ammo_routed(policy, snapshot) -> bool:
    """The ammunition step's deposit is owed: the town need ``deposit`` routes the visit to the
    Home (policy_town), whose page deposits the stacks (``_find_home_deposit``)."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and held.step == AMMO and snapshot.in_town
                and carried_ammo(snapshot) and not ammo_refused(policy, snapshot))


# -- the tidy step (the melee finale) ---------------------------------------------------------

def _new_kinds(policy, snapshot) -> int:
    """The supplies step's kinds the pack holds none of: each takes a new stack."""
    from hengbot import angband_finale
    return sum(1 for kind, target in angband_finale.phase_targets(policy, snapshot).items()
               if target > 0 and angband_finale.carried(snapshot, kind) <= 0)


def _slots_short(policy, snapshot, kinds: int) -> int:
    """The pack slots ``kinds`` new stacks lack beside the town's pack reserve (town_pack_budget
    ``MIN_TERMINAL_FREE_PACK_SLOTS``, the reserve ``home_take_fits`` keeps).  A stack drunk before
    the supplies come holds none (``drunk_next_slots``): n1-a life-550 2027-01-02 04:28:26, the
    check ran on the page that sold the Potion of Restore Wisdom the next decision drank, and that
    slot was the one the releases lacked."""
    from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS
    from hengbot.town_pack_budget import drunk_next_slots, free_slots
    return max(0, kinds + MIN_TERMINAL_FREE_PACK_SLOTS
               - free_slots(snapshot) - drunk_next_slots(snapshot))


def room_short(policy, snapshot) -> int:
    """The pack slots the supplies step lacks: one per new kind."""
    return _slots_short(policy, snapshot, _new_kinds(policy, snapshot))


def room_wanted(policy, snapshot) -> int:
    """``room_short`` with the kinds taken without a readiness counted too (angband_finale
    ``home_kept``: the Scrolls of *Destruction*, the Mushrooms of Restoring), where the Home holds
    one and the pack none.  What the tidy releases; only for ``room_short`` is a supply left out.

    n1-a life-550 2026-12-29 04:19: the scrolls waited at Home since the pack-room shed of 03:09,
    the room was made for the *Healing* and the Restore Mana alone, and the supplies step held the
    town for a fifth slot (town:blocked:repetition)."""
    from hengbot import angband_finale
    kept = sum(1 for kind in angband_finale.home_kept(snapshot)
               if angband_finale.carried(snapshot, kind) <= 0 and _home_stacks(policy, kind))
    return _slots_short(policy, snapshot, _new_kinds(policy, snapshot) + kept)


def _release_candidates(policy, snapshot) -> list:
    """The pack stacks the expedition has no use for (coordinator 2026-12-26: finale_use ``claim``
    names the user of every other), no equipment-transaction piece, none the Home refused this visit
    (policy_home ``_home_deposit_key``), and none a departure supply row needs (policy_home
    ``_carried_disposal_keeps_supplies``); the ones merging into a Home stack first.  Too few for the
    supplies' room, the ones used but required by no readiness follow (finale_use ``SPARED``)."""
    from hengbot import departure_shed, finale_use, town_pack_budget
    if policy._home_deposit_abandoned:
        return []
    unused, spared = [], []
    drunk = {item.slot for item in town_pack_budget.drunk_next(snapshot)}
    for item in snapshot.inventory:
        claim = finale_use.claim(policy, snapshot, item)
        if ((claim is None or (claim in finale_use.SPARED and item.slot not in drunk))
                and policy._item_signature(item) not in policy._home_rejected_deposits
                and not policy._equipment_transaction_owns_item(item)
                and policy._carried_disposal_keeps_supplies(snapshot, item, item.count)):
            (unused if claim is None else spared).append(item)
    for found in (unused, spared):
        found.sort(key=lambda item: not departure_shed.home_merges(policy, item))
    return unused if len(unused) >= room_short(policy, snapshot) else unused + spared


def packed(policy) -> bool:
    """The pack made its room for the supplies: what the expedition does not use waits at Home
    (finale_use ``claim``), the departure's Identify charges among it (policy_supply
    ``_identify_staff_ready``)."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and getattr(held, "packed", False))


def _tidy(policy, snapshot, held: Phase, note: str = "") -> None:
    """The tidy step, its deposits owed only while the room is short."""
    held.packed = room_wanted(policy, snapshot) > 0
    _go(policy, held, TIDY, note)


def releases(policy, snapshot) -> list:
    """The stacks the tidy deposits: as many of ``_release_candidates`` as ``room_wanted`` asks
    and the Home holds (departure_shed ``chosen``, the pack-room shed's one choice); none while the
    Home's rows are not known (``_census_owed``)."""
    from hengbot import departure_shed
    if not _home_current(policy):
        return []
    return departure_shed.chosen(policy, _release_candidates(policy, snapshot),
                                 room_wanted(policy, snapshot))


def tidy_releases(policy, snapshot, item) -> bool:
    """``item`` is one of the tidy step's deposits (policy_home ``_find_home_deposit``)."""
    held = getattr(policy, STATE, None)
    if held is None or held.step != TIDY or snapshot is None or not snapshot.in_town:
        return False
    signature = policy._item_signature(item)
    return any(policy._item_signature(stack) == signature for stack in releases(policy, snapshot))


def tidy_routed(policy, snapshot) -> bool:
    """The tidy step's deposit is owed: the town need ``deposit`` routes the visit to the Home."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and held.step == TIDY and snapshot.in_town
                and releases(policy, snapshot))


def _census_owed(policy, snapshot) -> bool:
    """A deposit dropped the Home's census with the room still short: what the Home can take is read
    (``town_key``) before the next deposit or a supply left out."""
    return not _home_current(policy) and room_wanted(policy, snapshot) > 0


def left_out(policy) -> tuple:
    """The supply kinds this preparation goes without for want of a pack slot (``_leave_out``): no
    count of them is taken, waited for or kept (angband_finale ``phase_targets``, ``carry_target``)."""
    return getattr(getattr(policy, STATE, None), "left", ())


def _leave_out(policy, snapshot, held) -> None:
    """Nothing the expedition does not use can go and the supplies' room is still short: the
    lowest-priority kind stays at Home (angband_finale ``LOWEST_SUPPLY``).  Needed and not in the
    pack, it asks no slot then; carried, it is the tidy's next deposit, if the Home takes it (else
    it stays with what the pack holds, its slot not won).  Asked again on every board of the step:
    the visit's sales can still make the room."""
    from hengbot import angband_finale
    kind, held.left = angband_finale.LOWEST_SUPPLY, ()
    if (room_short(policy, snapshot) <= 0 or releases(policy, snapshot)
            or kind not in angband_finale.phase_targets(policy, snapshot)):
        return
    held.left = (kind,)
    if angband_finale.carried(snapshot, kind) > 0 and not releases(policy, snapshot):
        held.left = ()


def reserve_use(policy, snapshot, item) -> int:
    """The slots of the town's pack reserve a supply's take may use (town_pack_budget
    ``home_take_fits``): those still short once the tidy gave what it could.  The reserve is the
    pick-ups' and the swaps' room; the battle's heals and casts come first."""
    from hengbot import angband_finale
    from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS
    held = getattr(policy, STATE, None)
    if (held is None or held.step != SUPPLIES
            or (item.tval, item.sval) not in angband_finale.phase_targets(policy, snapshot)):
        return 0
    return min(MIN_TERMINAL_FREE_PACK_SLOTS, room_short(policy, snapshot))


def tidy_done(policy, snapshot, held) -> None:
    """The room made, or nothing more to make it with (``_leave_out``): the supplies step, which
    takes what is still short from the town's reserve (``reserve_use``).  The kinds taken without
    a readiness (``room_wanted``) wait only for the deposits there are (``STEP_LIMIT`` bounds the
    step)."""
    if _census_owed(policy, snapshot):
        return
    _leave_out(policy, snapshot, held)
    if not releases(policy, snapshot):
        _go(policy, held, SUPPLIES, ",".join(f"without-{kind[0]}-{kind[1]}" for kind in held.left))


def dedicated_order(policy) -> bool:
    """The worn loadout's search is in the finale's rank: from the phase's loadout step on, and on
    the expedition."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and (held.lifted or held.step in (LOADOUT, SWAP, RECALL, DONE)))


def lifted(policy) -> bool:
    """The 95F cap is lifted (angband_cap): the phase's recall step and the expedition."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and held.lifted)


def running(policy) -> bool:
    """The phase is entered and not stopped: one of ``STEPS`` runs, or the expedition (``DONE``)."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and (held.lifted or held.step in (*STEPS, DONE)))


def holds_town(policy, snapshot) -> bool:
    """One of ``STEPS`` runs away from the Outpost: its work is this town's, and a plain way back waits
    (policy_town ``_cross_town_trip_holds_town``).  The Black Market circuit that came to this town
    answers so only while a supply is short, and the phase enters once none is (n1-a life-550
    2027-01-01 20:23:38, Telmora: the fixed quests' return would pay the inn from the tidy step)."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and snapshot.in_town and held.step in STEPS
                and policy._effective_town_id(snapshot) != 0)


def forbids_hunting(policy, snapshot) -> bool:
    """No dungeon guardian or strong unique is sought out while the finale is prepared.

    Owner 2026-11-26 (verbatim), the answer to 「決戦の準備中（体力回復と*体力回復*を集めている間）の
    n1-c の戦い方をどう変えますか？」: 「守護者は追わないが、薬は今まで通り使う」.  From the 95F
    exploration (angband_finale ``preparing``) to the expedition (the cap lifted, ``lifted``, or a
    99F/100F board of the battle) the gold and the supplies come from exploring, picking up and
    selling, the finale funds' dive (finale_bm_tour ``diving``) included; the potions are drunk as
    before (no reserve is added), and a fight that comes to the character is the ordinary survival
    and combat rules'.  n1-c life-222 (2026-11-26 01:13:26, decision 23603): back from 99F with the
    expedition's 30 Potions of Healing in the pack, the Castle's guardian read beatable, the
    conquest target (policy_quest ``_conquest_target``) took the Castle over Angband, and the
    character chased 『カロン』 and 皇帝『レイザーク』 on its 65F, owned Healing 33 -> 17.

    The askers (scripts/finale_hunt_gate_lint.py keeps the list whole): the conquest target, the
    target dungeon's final floor (policy ``_target_guardian_floor_id``: the guardian hunt of
    hunt_target and the guardian rung), the descent onto an unconquered guardian floor (policy
    ``_guardian_floor_blocked``) and the committed STRONG hunt of sensed hostiles with a unique
    among them (policy_combat ``_esp_threat_rest_key``)."""
    from hengbot import angband_finale  # import cycle
    if not angband_finale.preparing(snapshot) or lifted(policy):
        return False
    return not angband_finale.on_finale_floor(snapshot)


def uniques(policy, monsters) -> list:
    """The UNIQUE races among ``monsters`` (lib/edit/MonraceDefinitions.jsonc flags, fair play)."""
    races = policy._monrace_knowledge
    return [monster for monster in monsters
            if "UNIQUE" in getattr(races.get(monster.race_id), "flags", ())]


def recall_closed(policy, snapshot) -> bool:
    """On the 99F/100F floors of the expedition, Word of Recall is the battle's alone: read on
    success or once the Restore Mana is overspent (angband_finale_battle ``recall_permitted``,
    owner 2026-11-20 「帰還による離脱は成功時と魔力復活の薬を予定の倍以上使ったときのみ」); every
    other rule (deep_teleport, the summoner's, the ESP threat's, the emergencies) finds none."""
    from hengbot import angband_finale_battle  # import cycle
    return (angband_finale_battle.applies(policy, snapshot)
            and not angband_finale_battle.recall_permitted(policy, snapshot))


def owned_search_due(policy) -> bool:
    """The read-only search over the owned gear (policy_equipment): the check step only."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and held.step == CHECK)


# The steps before the swap step: no equipment swap starts while one of them runs (``holds_swap``).
BEFORE_SWAP = STEPS[:STEPS.index(SWAP)]


def holds_swap(policy) -> bool:
    """No equipment swap starts before the phase's swap step (policy_equipment): every step before
    it (``BEFORE_SWAP``).

    The ammunition, tidy and supplies steps were missing from the list.  n1-c life-231 (2026-12-05
    21:47:35, Zombie Magic-Eater Lv50, bot-a853b568c): the ordinary-order search of the check step
    started a swap in the supplies step that deposited the 強力射のロング・ボウ (the worn loadout's
    ordinary order does not wear it); the loadout step's search in the finale's rank then took it
    out again, and the visit's second exit from the Home met the first one's board
    (livelock:exhausted).  The swap step's own search decides what is worn and carried."""
    held = getattr(policy, STATE, None)
    return bool(held is not None and held.step in BEFORE_SWAP)


def routed(policy) -> bool:
    """The supplies step's Home errand is on foot: its need routes the visit to the Home."""
    errand = policy._home_errand
    return bool(errand.active and errand.request is not None and errand.request.purpose == PURPOSE)


def release_stopped(policy) -> bool:
    """A stopped Home errand of the supplies step: the phase stops by name and the errand is
    released (a stopped errand otherwise holds the whole bot: policy ``_decide``)."""
    errand = policy._home_errand
    if errand.request is None or errand.request.purpose != PURPOSE:
        return False
    held = getattr(policy, STATE, None)
    if held is not None and held.step == SUPPLIES:
        _stop(policy, held, f"supplies:withdrawal-{errand.stopped_fact or 'stopped'}")
    errand.release_stopped()
    return True


def excluded_ids(policy, items) -> frozenset:
    """The owned pieces out of the worn loadout's search: during the swap all but the target's,
    during the loadout step all but the entry's set once the check kept it (``_keep_entry_set``; a
    piece *Identified* since is the same piece)."""
    from hengbot.finale_owned_answer import kept_set
    held = getattr(policy, STATE, None)
    target = held.target if held is not None and held.step == SWAP else None
    if held is not None and held.step == LOADOUT:
        kept = kept_set(held.entry, items)
        target = None if kept is None else _pieces(kept)
    if target is None:
        return frozenset()
    return frozenset(owned.id for owned in items if _signature(owned.id) not in target)


def _signature(item_id: str) -> str:
    """The catalogue id's item part (``origin:signature:n``): the same piece wherever it is."""
    parts = item_id.split(":")
    return ":".join(parts[1:]) if len(parts) > 1 else item_id


def _pieces(entry) -> frozenset:
    """The item signatures of the set ``entry`` (equipment_optimizer ``EvaluatedLoadout``)."""
    return frozenset(_signature(item.id) for _, item in entry.loadout.slots)


def set_missing(policy, snapshot, loadout, metrics) -> list:
    """The equipment conditions ``loadout`` does not meet (angband_finale ``_missing``): its flags
    and the board's intrinsic abilities, its speed after the weight, and its *Destruction* means
    (the absorbed power unless the set wears a NO_MAGIC, else a staff the board makes reliable)."""
    from hengbot import angband_finale, destruction_means, destruction_use
    from hengbot.equipment_optimizer import ABILITY_FLAG, EvaluatedLoadout, finale_missing
    if finale_style.finale_style(snapshot) == finale_style.MELEE:
        # The melee finale's gates (melee_finale_table, supervisor 2026-12-05 stage S3).
        from hengbot.equipment_optimizer import melee_finale_missing
        return sorted(melee_finale_missing(EvaluatedLoadout(loadout, metrics)))
    from hengbot.me_power_success import TR_NO_MAGIC
    from hengbot.speed_valuation import loadout_speed, meets_speed_gate
    flags = loadout.flags
    names = {**ABILITY_FLAG, angband_finale.RESIST_CURSE: 148, "resist_blind": 56,
             "resist_lite": 54}
    abilities = {name for name, flag in names.items() if flag in flags}
    abilities |= {name for name, sources in ability_sources.ability_source_map(snapshot.player).items()
                  if set(sources) & angband_finale.INTRINSIC_SOURCES}
    absorbed = (destruction_means.Means(policy, snapshot).optimizer_without_gear()
                and TR_NO_MAGIC not in flags)
    missing = angband_finale._missing(
        policy, snapshot, frozenset(abilities), speed_met=meets_speed_gate(loadout_speed(metrics)),
        means_held=absorbed or destruction_use.holds_means(policy, snapshot))
    # The finale rank's gates the set misses (owner 2026-11-24 「加速+25 知力18/150 耐久18/200
    # 閃光轟音時間以外の耐性を必須とする」; the INT line is equipment_optimizer ``finale_int_minimum``,
    # 18/120 with sustain INT else 18/150, and water is scored, not required, both the
    # coordinator's of 2026-12-17): INT, CON and every required element (equipment_optimizer
    # ``FINALE_REQUIRED_RESISTANCES``), by name.
    entry = EvaluatedLoadout(loadout, metrics)
    if finale_style.spell(snapshot):
        # The same search's set, judged by the SPELL style's gates: resist blindness itself in place
        # of the DEVICE's blindness-or-light, the INT line, the casts and the failure.
        from hengbot import spell_finale  # import cycle
        missing = [name for name in missing if name != "|".join(angband_finale.BLIND_OR_LITE)]
        gates = spell_finale.set_gates(policy, snapshot, entry)
    else:
        gates = finale_missing(entry)
    return sorted(set(missing) | {gate for gate in gates if gate not in abilities})


def _best(preparation):
    return getattr(getattr(preparation, "result", None), "best", None)


def fix_target(policy, snapshot, preparation) -> None:
    """policy_equipment, the worn loadout's search in the finale's rank during the loadout step:
    its chosen set becomes the phase's fixed target, or the phase stops."""
    held = getattr(policy, STATE, None)
    if held is None or held.step != LOADOUT:
        return
    best = _best(preparation)
    if best is None and "home-scan-incomplete" in (getattr(preparation, "blockers", ()) or ()):
        # The search did not run over the whole Home: another Home take or deposit of this visit
        # left its scan incomplete (n1-b life-411 2026-11-21 14:26:13, the swap's deposits just
        # before; the step stopped as loadout:no-set and the supplies were deposited again).  The
        # supplies step reads the Home and comes back here.
        _go(policy, held, SUPPLIES, "home-scan-incomplete")
        return
    if best is None:
        _stop(policy, held, "loadout:no-set")
        return
    missing = set_missing(policy, snapshot, best.loadout, best.metrics)
    if missing:
        _stop(policy, held, "loadout:" + ",".join(missing))
        return
    held.target = _pieces(best)
    _go(policy, held, SWAP, f"{len(held.target)} pieces")


def check_done(policy, snapshot) -> None:
    """The check step's done-check, on its own search's result (``_angband_finale_feasibility``).

    policy_equipment runs it where that search finishes, as ``fix_target`` the loadout step's:
    the step otherwise ended only on the next board's ``observe``, and the decision whose search
    chose the set still held the swap (``holds_swap``) of the target it searched, so the
    departure's equipment verdict was unmet with no town work left and the town stopped
    (n1-c life-222 2026-11-26 07:46:59, town:blocked:unmet:equipment_departure_ready after a
    restart re-entered the phase).  A search that ran over the whole owned gear and chose no set
    stops the phase as ``check:no-set`` (the loadout step's ``loadout:no-set``) instead of holding
    the swap until the step limit; a search the optimizer refused (a Home census to read again,
    say) waits for the next one."""
    held = getattr(policy, STATE, None)
    if held is None or held.step != CHECK:
        return
    feasibility = getattr(policy, "_angband_finale_feasibility", None)
    best = _best(feasibility)
    if best is None:
        if (feasibility is not None and getattr(feasibility, "result", None) is not None
                and not getattr(feasibility, "blockers", ())):
            _stop(policy, held, "check:no-set")
        return
    missing = set_missing(policy, snapshot, best.loadout, best.metrics)
    unowned = [] if missing else _supplies_short(policy, snapshot)
    # This set's plan can ask more than the one the phase entered for.
    held.entry = _keep_entry_set(policy, snapshot, held) if unowned else None
    if unowned and held.entry is None and _lift_to_buy(policy, held, unowned, "check"):
        return
    if missing:
        _stop(policy, held, "check:" + ",".join(missing))
    elif not finale_style.device(snapshot):
        # The melee finale keeps its launcher and rounds (the opening shots, design 2), and the
        # owner's 2026-11-23 deposit is the Magic-Eater's: no ammunition step; the pack's room first.
        _tidy(policy, snapshot, held, "no-ammo-step")
    else:
        _go(policy, held, AMMO)


def _check_calibration(policy, snapshot, held) -> None:
    """The check step's search needs the character's calibration (policy_equipment answers
    ``calibration-required`` without one and runs no search, so ``check_done`` never ran): its
    owner is asked for it (policy_calibration ``_calibration_acquisition``: the dump requested, which
    the periodic dump key posts in place of this decision's filler), and a calibration no dump can
    give stops the phase by name (``check:calibration-unacquirable:<why>``).  A timed effect the
    sheet cannot read waits on the board until it runs out, and a dump refused at this board
    (``calibration-refused:<why>``: a worn piece unidentified, say) waits for the ordinary town
    work that changes it (the worn identification, before the town's end); the step's
    ``STEP_LIMIT`` bounds both, the reason then in the phase's log.

    n1-c life-235 (2026-12-11 23:05:45-23:06:05, Zombie Magic-Eater Lv50, back from 99F): the
    calibration was refused for the timed resistances of the expedition's Potions of Resistance, the
    resistances ran out during the visit, nothing asked for the dump again, and the town held
    ``town:finale-hold:phase`` 46 times until town:blocked:repetition, the Restore Mana and the
    *Healing* still at Home."""
    from hengbot.policy_calibration import UNACQUIRABLE
    answer = policy._calibration_acquisition(snapshot)
    if answer is not None and answer.startswith(UNACQUIRABLE):
        _stop(policy, held, f"check:{answer}")


def stop_refused_swap(policy) -> None:
    """The town's departure asked while the swap step waits (finale_hold ``town_key``): a rest of the
    swap only the pack's room refuses, with no exchange under way, stops the phase by the planner's
    own blocker (``swap:pack-space-required:<slots>``).  No town work is left to make that room;
    n1-a life-550 (2026-12-30 00:26-00:27) waited for it until town:blocked:repetition."""
    from hengbot import equipment_target
    held = getattr(policy, STATE, None)
    if held is None or held.step != SWAP or policy._equipment_transaction_session is not None:
        return
    blockers = equipment_target.loadout_target_blockers(policy)
    if blockers and all(blocker.startswith("pack-space-required:") for blocker in blockers):
        _stop(policy, held, f"{SWAP}:{blockers[0]}")


def departure_reached(policy, snapshot) -> None:
    """The town's Word of Recall read while a step before ``recall`` runs: the town had nothing
    left to do for that step, so the phase stops and the 95F departure goes on."""
    held = getattr(policy, STATE, None)
    if held is not None and held.step in (HOME, CHECK, AMMO, TIDY, SUPPLIES, LOADOUT, SWAP):
        _stop(policy, held, f"{held.step}:unfinished-at-departure")


# -- the steps -------------------------------------------------------------------------

def _home_current(policy) -> bool:
    return bool(policy._home_knowledge_current and not policy._home_knowledge_invalidated
                and policy._equipment_catalog.home_scan_complete)


def observe(policy, snapshot, rows: dict | None) -> None:
    """Every decision (angband_finale ``observe``): the town board's step and its done-check;
    ``rows`` is that board's readiness (None out of town or short of the 95F exploration)."""
    held = phase(policy)
    if not snapshot.in_town:
        restarted, held.in_town = held.in_town is None, False
        if not held.lifted and restarted and expedition_evident(policy, snapshot):
            # The mark lives in the process only: a process started on the expedition's floor
            # takes it again from what the game shows (n1-c life-217 2026-11-21 14:41:02, restarted
            # on 100F beside the Serpent of Chaos: no battle, the ordinary rungs climbed and
            # recalled, and it died at 14:41:09).
            held.lifted = True
            held.log.append((policy._decision_sequence, DONE, "restart-on-finale-floor"))
            held.packed = not finale_style.device(snapshot)
        if held.lifted:
            held.step = DONE  # the recall read: the expedition carries the mark
        elif held.step != DONE:
            _reset(held)
        return
    arrival, held.in_town = held.in_town is False, True
    if arrival:
        _reset(held)
    if rows is None:
        if held.step != IDLE:
            _reset(held)
        return
    if held.step in (DONE, STOPPED):
        return
    from hengbot import angband_finale
    elapsed = policy._decision_sequence - held.since
    if held.step != IDLE and elapsed > STEP_LIMIT[held.step]:
        if held.step == CHECK and policy._character_calibration is None:
            held.log.append((policy._decision_sequence, CHECK,
                             f"calibration:{policy._calibration_unavailable_reason}"))
        _stop(policy, held, f"{held.step}:step-limit")
        return
    if held.step == IDLE:
        if (not angband_finale.unowned(rows) and angband_finale.census_known(policy)
                and policy._equipment_transaction_session is None
                and not snapshot.player.recalling):
            _go(policy, held, HOME)
        else:
            return
    if held.step == HOME:
        if not _home_current(policy):
            return
        if short := angband_finale.unowned(rows):
            if not _lift_to_buy(policy, held, short, "home"):
                _stop(policy, held, "home:supplies-not-owned")
            return
        policy._angband_finale_feasibility = None
        held.entry = angband_finale.owned_set(policy)
        _go(policy, held, CHECK)
        return
    if held.step == CHECK:
        check_done(policy, snapshot)
        return
    if held.step == AMMO:
        stacks = carried_ammo(snapshot)
        if not stacks:
            # A full pack stops the supplies' withdrawal: the same tidy step (coordinator 2026-12-26).
            if room_short(policy, snapshot) > 0 or releases(policy, snapshot):
                _tidy(policy, snapshot, held)
            else:
                _go(policy, held, SUPPLIES)
        elif ammo_refused(policy, snapshot):
            _stop(policy, held, "ammo:deposit-refused")
        return
    if held.step == TIDY:
        tidy_done(policy, snapshot, held)
        return
    if held.step == SUPPLIES:
        errand = policy._home_errand
        if (errand.request is not None and errand.request.purpose == PURPOSE
                and errand.state.value == "failed"):
            _stop(policy, held, "supplies:withdrawal-failed")
            return
        without = {angband_finale.SUPPLY_NAMES[kind] for kind in left_out(policy)}
        carried = {name: row for name, row in rows["carried"].items() if name not in without}
        if (angband_finale.ready(carried) and not routed(policy)
                and _kept_stack(policy, snapshot) is None
                and policy._equipment_transaction_session is None
                and policy._equipment_catalog.home_scan_complete):
            _go(policy, held, FOOD if food_wanted(snapshot) and not food_done(snapshot) else LOADOUT)
        return
    if held.step == FOOD:
        if held.food_dropped is None and food_done(snapshot):
            _go(policy, held, LOADOUT, f"{FOOD_WANDS} wands")
        return
    if held.step == SWAP:
        worn = frozenset(_signature(owned.id) for owned in policy._equipment_catalog.items
                         if owned.origin == "equipped")
        if worn != held.target or policy._equipment_transaction_session is not None:
            return
        missing = angband_finale.board_missing(policy, snapshot)
        if missing:
            _stop(policy, held, "swap:" + ",".join(missing))
            return
        if carried_ammo(snapshot) and finale_style.device(snapshot):
            # Owner 2026-11-23 「全て自宅に預ける」: no expedition with a round in the pack (the
            # ammunition step deposited them; nothing takes them out again: ``no_ammunition``).
            _stop(policy, held, "swap:ammo-carried")
            return
        if policy._find_edible(snapshot) is None:
            # Owner 2026-11-21 (LOCKED) 「空腹で死ぬ前に帰還するように修正」: no expedition without
            # something to eat (food, or for a MANA race a charged wand or staff); the ordinary town
            # supply buys it and the next visit enters again.
            _stop(policy, held, "swap:no-food")
            return
        held.lifted = True
        _go(policy, held, RECALL)
        return
    if held.step == RECALL and snapshot.player.recalling:
        _go(policy, held, DONE)


def _short_stack(policy, snapshot):
    """(kind, Home stack, count, addressable) of the first finale kind the pack holds short of its
    count, with a stack in the Home catalogue; (kind, None, count, False) when the catalogue holds
    none.  ``addressable``: the stack's slot is still valid (before ``_home_knowledge_valid_before``;
    another take earlier in the list leaves the later slots to a fresh census, which the filed
    errand reads itself: n1-c life-217 2026-11-21 11:31:14, the *Healing* take at slot 4 left the
    Restore Mana at slots 6-7 unaddressed and the step stopped as if none were at Home)."""
    from hengbot import angband_finale
    targets = angband_finale.phase_targets(policy, snapshot)
    for kind, target in targets.items():
        missing = target - angband_finale.carried(snapshot, kind)
        if missing <= 0:
            continue
        # Every stack of the kind, deferred or not (``_home_stacks``).
        found = _home_stacks(policy, kind)
        addressable = [item for index, item in found
                       if index < policy._home_knowledge_valid_before]
        if addressable:
            return kind, addressable[0], missing, True
        if found:
            return kind, found[0][1], missing, False
        return kind, None, missing, False
    return _kept_stack(policy, snapshot)


def _kept_stack(policy, snapshot):
    """(kind, Home stack, count, addressable) of the first kind taken with no readiness behind it
    (angband_finale ``home_kept``: every Mushroom of Restoring, owner 2026-11-21; the Scrolls of
    *Destruction* up to five, owner 2026-12-19) the pack holds short of its count with a stack in
    the current Home catalogue, else None: none at Home is no shortage, and neither is one the pack
    has no room for once the tidy gave what it could (``home_take_fits``, the errand's own
    admission: a take it refuses is never filed, and the step waited for it: ``room_wanted``)."""
    from hengbot import angband_finale
    from hengbot.town_pack_budget import home_take_fits
    for kind, carry in angband_finale.home_kept(snapshot).items():
        missing = carry - angband_finale.carried(snapshot, kind)
        found = _home_stacks(policy, kind) if missing > 0 and policy._home_knowledge_current else []
        if found:
            index, item = found[0]
            count = min(missing, item.count)
            if home_take_fits(snapshot, item, count, policy=policy):
                return kind, item, count, index < policy._home_knowledge_valid_before
    return None


def _home_stacks(policy, kind) -> list:
    """[(index, stack)] of ``kind``'s aware stacks in the Home catalogue.

    A stack the visit's ordinary Home takes deferred (``_deferred_home_items``) is still there:
    the deferral is those takes' own give-up for the visit, and the supplies step takes its
    stacks through its own errand, whose failure stops the phase by name (``release_stopped``,
    ``supplies:withdrawal-failed``).  n1-c life-222 (2026-11-26 09:09:18-09:09:20, decisions
    2934-2940): the Home pass's shortage queue (``home:queue-catalogue-shortage``) bound the
    *Healing* and the Restore Mana the step was taking, gave them up for the visit when the
    step's own takes emptied its first entry, and the step then read the 46 Restore Mana at Home
    as none and stopped as ``supplies:not-at-home:75-40``; the town stopped under
    ``town:blocked:finale-prep-stopped:...`` with every supply owned."""
    return [(index, item) for index, item in enumerate(policy._home_knowledge_items)
            if (item.tval, item.sval) == kind and getattr(item, "aware", True)]


def _restoring_at_home(policy) -> list:
    """[(index, stack)] of the Mushrooms of Restoring in the current Home catalogue."""
    from hengbot import angband_finale
    if not policy._home_knowledge_current:
        return []
    return _home_stacks(policy, angband_finale.RESTORING)


def _read_home_key(policy, snapshot) -> str | None:
    """The phase's Home read (``~9``, no game time): the census the home step waits for, and the
    one the supplies step reads again when another Home take or deposit dropped it."""
    if not policy._home_knowledge_current and not policy._home_knowledge_invalidated:
        policy._home_knowledge_invalidated = True  # the census to read is this visit's
    if not policy._home_catalogue_scan_owed() and not (
            policy._home_knowledge_scan_inflight
            or policy._home_knowledge_scan_epoch is not None):
        return None
    key = policy._town_producer_entry(
        "home-full-knowledge", lambda: policy._home_full_knowledge_key(snapshot),
        family="home-scan")
    if key is not None and policy.last_reason == "home:request-knowledge-scan":
        policy.last_reason = HOME_REASON
    return key


def food_wanted(snapshot) -> bool:
    """The food step applies: a MANA race (its food the charges of wands and staves)."""
    from hengbot.policy_constants import FOOD_TYPE_MANA
    return snapshot.player.food_type == FOOD_TYPE_MANA


def food_stacks(snapshot) -> list:
    """The pack's identified Wands of Wonder (magic_eater_devices ``is_staple_food``), by stack."""
    from hengbot.magic_eater_devices import is_staple_food
    return [item for item in snapshot.inventory if is_staple_food(item)]


def food_done(snapshot) -> bool:
    """FOOD_WANDS stacks of the Wand of Wonder, each inscribed, the inscriptions distinct, and the
    charges the departure's food (magic_eater_devices ``staple_needs_recharge``: the fullest stack
    at MANA_FOOD_CHARGE_TARGET or more).

    A drained stack among them is no reason to stay (owner 2026-11-26 「魔力充填の巻物を10巻持って
    いき、空腹かつ3本とも空の場合のみ充填して食料とする」): the battle refills it from the ten Scrolls of
    Recharging the supplies step carried (finale_recharge_food), and no scroll is read in town.
    n1-b life-419 (2026-11-28 07:24, Zombie Magic-Eater CL50, speed +26 on the stop board, slow
    digestion) held 謎の魔法棒 {@E1} 19, {@E2} 0 and {@E3} 19 and stopped here as
    ``food:wonder-uncharged`` with every supply owned: 38 charges are 190000 food (5000 a charge,
    cmd-item/cmd-eat.cpp exe_eat_charge_of_magic_device), at 36 - 5 = 31 every 50 game turns
    (core/speed-table.cpp, player/digestion-processor.cpp:38-58) about 300000 game turns, where
    n1-c life-223's whole Serpent expedition (recall to 99F at 21:17 to the win at 22:27, its
    playrecord) took about 4900 game turns (one game day is TURNS_PER_TICK * TOWN_DAWN = 100000,
    system/gamevalue.h:12-13)."""
    from hengbot.magic_eater_devices import staple_needs_recharge
    stacks = food_stacks(snapshot)
    labels = [item.inscription for item in stacks]
    return (len(stacks) >= FOOD_WANDS and all(labels) and len(set(labels)) == len(labels)
            and not staple_needs_recharge(snapshot))


def food_retention(snapshot, item) -> int:
    """The part of the pack's Wand of Wonder stack ``item`` the food step keeps (angband_finale
    ``retention``, the one carry the Home deposit and the sales read): one wand on each of the
    first FOOD_WANDS stacks, the stacks this step inscribed first, and on the first kept stack that
    can still be split, the wands the missing stacks are split from.

    The carry counts wands per stack, not per kind in pack order: n1-d life-008 (2026-12-11
    20:18:00-20:18:28, Zombie Magic-Eater Lv49) held 15 in one stack; the step split one off
    ({@E1} 1 beside {@E2} 14), the kind's carry of three went to the 14 ahead of it in the pack,
    the Home deposited the split wand as surplus, and the step split the next one and relabelled
    it with the freed label, 25 drops until town:blocked:stage-deadline:home."""
    stacks = food_stacks(snapshot)
    kept = ([stack for stack in stacks if stack.inscription in FOOD_LABELS]
            + [stack for stack in stacks if stack.inscription not in FOOD_LABELS])[:FOOD_WANDS]
    if not any(stack.slot == item.slot for stack in kept):
        return 0
    source = next((stack for stack in kept if stack.count >= 2), None)
    owed = FOOD_WANDS - len(kept) if source is not None and source.slot == item.slot else 0
    return min(item.count, 1 + owed)


def _free_label(taken) -> str | None:
    return next((label for label in FOOD_LABELS if label not in taken), None)


def _food_offer(policy, key, step, effect):
    policy._offer_execution(
        key, producer="finale-prep", work_id=f"finale-prep-food:{step}",
        next_step=f"finale-prep.food.{step}", expected_effect=effect)
    return key


def _inscribe(policy, snapshot, held, item, taken) -> str | None:
    from hengbot.item_reservation import reserved_item_command
    label = _free_label(taken)
    prefix = reserved_item_command(policy, snapshot, "inscribe", item, "finale-prep")
    if label is None or prefix is None:
        _stop(policy, held, "food:inscribe-refused")
        return None
    policy.last_reason = f"{FOOD_REASON}:inscribe"
    return _food_offer(policy, prefix + label + "\r", "inscribe", "inscription-changed")


def _food_key(policy, snapshot, held: Phase) -> str | None:
    """The food step's next key (outside the stores: a store page is left first)."""
    from hengbot.home_errand import HomeErrandRequest
    from hengbot.item_reservation import reserved_item_command
    from hengbot.magic_eater_devices import SV_WAND_WONDER
    from hengbot.model import TVAL_WAND
    from hengbot.policy_constants import LEAVE_STORE_KEY
    if snapshot.store is not None:
        policy.last_reason = f"{FOOD_REASON}:close-store"
        return _food_offer(policy, LEAVE_STORE_KEY, "close-store", "store-exited")
    stacks = food_stacks(snapshot)
    labels = {item.inscription for item in stacks if item.inscription}
    here = snapshot.grid_at(snapshot.player.position)
    on_floor = here is not None and TVAL_WAND in (here.object_tvals or ())
    if held.food_dropped is not None:
        if not on_floor:
            held.food_dropped = None  # picked up: the next board decides again
            return None
        twin = next((item for item in stacks if item.inscription == held.food_dropped), None)
        if twin is not None:
            # The pack's stack still bears the dropped one's inscription: a new one first, so the
            # pick-up does not merge them.
            return _inscribe(policy, snapshot, held, twin, labels | {held.food_dropped})
        policy.last_reason = f"{FOOD_REASON}:pickup"
        return _food_offer(policy, "g", "pickup", "item-picked-up")
    if food_done(snapshot):
        return None
    for item in stacks:
        if not item.inscription:
            return _inscribe(policy, snapshot, held, item, labels)
    if len(stacks) >= FOOD_WANDS:
        # The stacks are split and inscribed, and their charges fall short of the departure's food
        # (``food_done``): the ordinary town supply refills them (me_staff_sequence's Tower trip,
        # 「減ったら塔でチャージする」, owner 2026-10-30), bounded by this step's limit.
        return None
    splittable = next((item for item in stacks if item.count >= 2), None)
    if splittable is not None:
        if on_floor:
            _stop(policy, held, "food:floor-occupied")
            return None
        prefix = reserved_item_command(policy, snapshot, "drop", splittable, "finale-prep")
        if prefix is None:
            _stop(policy, held, "food:drop-refused")
            return None
        held.food_dropped = splittable.inscription
        policy.last_reason = f"{FOOD_REASON}:drop"
        return _food_offer(policy, prefix + "1\r", "drop", "item-dropped")
    if policy._home_errand.active:
        return None
    stock = next((item for index, item in enumerate(policy._home_knowledge_items)
                  if index < policy._home_knowledge_valid_before
                  and (item.tval, item.sval) == (TVAL_WAND, SV_WAND_WONDER)
                  and getattr(item, "aware", True)), None)
    if stock is None:
        if not _home_current(policy):
            return _read_home_key(policy, snapshot)
        _stop(policy, held, f"food:wonder-short:{sum(item.count for item in stacks)}")
        return None
    policy._file_home_errand(
        snapshot, HomeErrandRequest(policy._item_signature(stock), 1, "home-catalog", PURPOSE),
        knowledge_current=policy._home_knowledge_current)
    return None


def town_key(policy, snapshot) -> str | None:
    """The phase's own keys (the objectives ladder, before the ordinary town work): the Home read
    of the home step, and of a tidy whose deposit dropped the census (``_census_owed``); the supplies step files its Home errands here (the need ``CATEGORY`` then
    routes the visit to the Home) and returns None."""
    held = getattr(policy, STATE, None)
    if held is None or not snapshot.in_town or snapshot.player.recalling:
        return None
    if held.step == HOME and not _home_current(policy):
        return _read_home_key(policy, snapshot)
    if (held.step == TIDY and policy._home_atomic_deposit_pending is None
            and _census_owed(policy, snapshot)):
        return _read_home_key(policy, snapshot)
    if held.step == CHECK:
        _check_calibration(policy, snapshot, held)
        return None
    if held.step == FOOD:
        return _food_key(policy, snapshot, held)
    if held.step != SUPPLIES or policy._home_errand.active:
        return None
    from hengbot import angband_finale
    from hengbot.home_errand import HomeErrandRequest
    short = _short_stack(policy, snapshot)
    if short is None:
        # Every count carried: the loadout step's search runs over the whole Home, so a scan
        # another Home operation left incomplete is read first (``fix_target``).
        if not policy._equipment_catalog.home_scan_complete:
            return _read_home_key(policy, snapshot)
        return None
    kind, stack, missing, addressable = short
    if stack is None:
        if not _home_current(policy):
            # Another Home take or deposit of this visit dropped the census (n1-c life-217
            # 2026-11-21 11:32:56: the full-home-sale take emptied the catalogue and the step
            # stopped as not-at-home with 98 Healing there): read it again first.
            return _read_home_key(policy, snapshot)
        _supplies_short(policy, snapshot)
        if not _lift_to_buy(policy, held, (angband_finale.SUPPLY_NAMES.get(kind, ""),), "supplies"):
            _stop(policy, held, f"supplies:not-at-home:{kind[0]}-{kind[1]}")
        return None
    policy._file_home_errand(
        snapshot, HomeErrandRequest(policy._item_signature(stack), min(missing, stack.count),
                                    "home-catalog", PURPOSE),
        knowledge_current=policy._home_knowledge_current and addressable)
    return None


def describe(policy) -> dict | None:
    held = getattr(policy, STATE, None)
    if held is None:
        return None
    return {"step": held.step, "lifted": held.lifted, "stopped": held.stopped,
            "target": sorted(held.target) if held.target else None, "log": list(held.log[-12:])}
