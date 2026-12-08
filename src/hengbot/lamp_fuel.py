"""What the player knows about the fuel of a worn unidentified lantern.

Owner 2026-10-31 (n1-c life-072, 「直す」): right after descending to Yeek cave
1F the bot poured all five flasks into a burning lantern; every pour was
answered 「ランプに油を注いだ。」「ランプの油は一杯だ。」.  An unidentified
lantern hides its fuel, so the refill rules have to use what the player is
shown instead:

* the game's own reply to a refill.  cmd-refill.cpp do_cmd_refill_lamp clamps
  the fuel to FUEL_LAMP and prints 「ランプの油は一杯だ。」 / "Your lamp is
  full."; from then on the lamp burns at most one fuel per TURNS_PER_TICK game
  turns (object/lite-processor.cpp reduce_lite_life), so the fuel left is at
  least FUEL_LAMP minus the elapsed ticks.
* the game's report that a monster ate the light.  monster-eating.cpp
  process_eat_lite takes 250 + randint1(250) fuel per EAT_LITE blow and,
  unless the player is blind, prints 「明かりが暗くなってしまった。」 /
  "Your light dims."; object/lite-processor.cpp prints 「明かりが消えてしまった！」
  / "Your light has gone out!" when the fuel runs out.  Each dimming lowers
  the least fuel left by the most a blow can take, and the light going out
  leaves none (#47 D57, n1-c life-085: a Super Great Silver Jelly drained the
  lantern dark; the refill of 108,600 game turns earlier still left a known
  floor of about 4,100 fuel, so every refill was refused and the dark walk
  had no recovery).
* whether the lantern still lights the player.  A lantern without fuel adds
  no light radius (specific-object/torch.cpp update_lite_radius), so the
  exported ``light_radius`` drops to 0 unless another source lights, and the
  own grid goes unseen in the dark (``can_see_own_grid``).

Every refill producer reaches an unidentified lantern through
``_light_refill_item`` or ``_unknown_lantern_departure_refill_item``, and both
ask here.

The worn Q34 lantern (owner 2026-11-06, 「燃料があれば出発してよい」:
「ランタンに燃料が残っていれば、油が5本に届かなくても出発します。財宝感知の巻物を
売って油を足す決まりも、このランタンに使います。」) departs on the fuel these
facts show it holds, and an out one is the oil sale's lantern
(``q34_worn_lantern_lit`` / ``q34_worn_lantern_out``).  Other lanterns keep
the five flasks.  Town and floor read it by the same facts: the run the town
let leave on a lit lantern is not sent back up for oil on its arrival (n1-b
lives 326-328 2026-11-06 19:27-19:40, n1-c 148 and 152:
fundraising-run-exhausted on Yeek cave 1F every run until fundraise-limit),
and a lantern seen out there still ends the run.
"""

from __future__ import annotations

import re

from hengbot.equipment_optimizer import q34_item_tagged
from hengbot.item_identity import without_trailing_block_loose
from hengbot.policy_constants import LANTERN_FULL_FUEL, LANTERN_REFILL_FUEL, TORCH_REFILL_FUEL
from hengbot.town_arbiter import HENGBAND_TURNS_PER_TICK

LAMP_FULL_MESSAGES = frozenset({"ランプの油は一杯だ。", "Your lamp is full."})
LIGHT_DIMS_MESSAGES = frozenset({"明かりが暗くなってしまった。", "Your light dims."})
LIGHT_OUT_MESSAGES = frozenset({"明かりが消えてしまった！", "Your light has gone out!"})
LAMP_FUELED_MESSAGES = frozenset({"ランプに油を注いだ。", "You fuel your lamp."})
EAT_LITE_MAX_FUEL = 500  # monster-eating.cpp process_eat_lite: 250 + randint1(250)
_MEMORY = "_lamp_full_memory"
_SEEN_OUT = "_lamp_seen_out_identity"
_REPEAT_SUFFIX = re.compile(r" <x([1-9]\d*)>$")


def spent_without_refill(item, carried, *, worn: bool) -> bool:
    """Whether a known torch or lantern is at or under its refill line with no refill in ``carried``
    (the pack; ``worn``: ``item`` is the worn light, else one of ``carried``).

    The one fuel question of the light choice (policy ``_light_to_wield`` asks it of the worn
    light and of the candidate alike; the town search leaves such a carried light out,
    policy_equipment ``_operational_equipment_catalog``).  A lantern's refill is a flask of oil
    (LANTERN_REFILL_FUEL), a torch's another fuelled torch (TORCH_REFILL_FUEL; the rest of its own
    stack counts): the same lines and refills as policy_supply ``_light_refill_item``.  A light
    whose fuel is not shown (unidentified) or that burns no fuel is never spent here.

    n1-b life-441 (2026-12-08 20:41, Lv9 Magic-Eater): only the worn light was asked.  The ego
    不朽の眼の松明 (89 turns, no spare torch) was the visit target's light over the 真鍮のランタン
    (5112 turns, five flasks): worn lantern, the target put the torch on; worn torch, the low-fuel
    rule put the lantern back -- 19 swaps, town:blocked:stage-deadline:equipment three times.
    """
    if not getattr(item, "known", False) or not item.is_light:
        return False
    if item.is_lantern:
        line = LANTERN_REFILL_FUEL
        refills = any(other.is_oil and other.fuel > 0 for other in carried)
    elif item.is_torch:
        line = TORCH_REFILL_FUEL
        # A carried torch is counted among its own fuelled torches: one of them is not a refill.
        fuelled = sum(other.count for other in carried if other.is_torch and other.fuel > 0)
        refills = fuelled > (0 if worn else 1)
    else:
        return False
    return item.fuel <= line and not refills


def _worn_lantern(snapshot):
    light = next((item for item in snapshot.equipment if item.is_light), None)
    return light if light is not None and light.is_lantern else None


def _lantern_identity(lantern) -> str:
    # The pseudo-ID inscription changes while worn ({並, Q34} -> {高級品, Q34}).
    return without_trailing_block_loose(lantern.name)


def _counted(messages, texts) -> int:
    """How many times the board's messages report one of ``texts``."""
    count = 0
    for message in messages:
        repeat = _REPEAT_SUFFIX.search(message)
        if _REPEAT_SUFFIX.sub("", message) in texts:
            count += int(repeat.group(1)) if repeat else 1
    return count


def observe(policy, snapshot) -> None:
    """Remember the turn of the last 「ランプの油は一杯だ。」 for the worn lantern,
    and the fuel the board's messages say was taken since."""
    _observe_seen_out(policy, snapshot)
    lantern = _worn_lantern(snapshot)
    memory = getattr(policy, _MEMORY, None)
    if lantern is None or lantern.known:
        if memory is not None:
            setattr(policy, _MEMORY, None)
        return
    identity = _lantern_identity(lantern)
    if _counted(snapshot.messages, LAMP_FULL_MESSAGES):
        memory = (identity, snapshot.turn, 0)
    elif memory is not None and memory[0] != identity:
        memory = None
    if memory is not None:
        taken = (LANTERN_FULL_FUEL if _counted(snapshot.messages, LIGHT_OUT_MESSAGES)
                 else EAT_LITE_MAX_FUEL * _counted(snapshot.messages, LIGHT_DIMS_MESSAGES))
        memory = (memory[0], memory[1], _taken(memory) + taken)
    setattr(policy, _MEMORY, memory)


def _taken(memory) -> int:
    return memory[2] if len(memory) > 2 else 0


def _observe_seen_out(policy, snapshot) -> None:
    """Remember the unidentified lantern the board showed out while worn.

    n1-b life-330 (2026-11-06 21:53-21:54): the worn {並, Q34} lantern went out
    in town (「明かりが消えてしまった！」); wield-light put a torch on, and the
    equipment optimizer, which reads an unidentified lantern's fuel as unknown
    rather than empty, took the torch off for the dark lantern again, 26 times
    until town:blocked:owner-retired-burst.  Once the lantern is in the pack
    the board no longer shows it, so the sight is kept until a refill reaches
    it (cmd-refill.cpp: 「ランプに油を注いだ。」) or it is seen lit again.
    """
    remembered = getattr(policy, _SEEN_OUT, None)
    if remembered is not None and _counted(
        snapshot.messages, LAMP_FUELED_MESSAGES | LAMP_FULL_MESSAGES
    ):
        remembered = None
    lantern = _worn_lantern(snapshot)
    if lantern is not None and not lantern.known:
        out = unidentified_lantern_out(snapshot)
        identity = _lantern_identity(lantern)
        if out is True:
            remembered = identity
        elif out is False and remembered == identity:
            remembered = None
    if remembered != getattr(policy, _SEEN_OUT, None):
        setattr(policy, _SEEN_OUT, remembered)


def unidentified_lantern_seen_out(policy, item) -> bool:
    """Whether ``item`` is an unidentified lantern the board last showed out.

    A known empty lantern is already excluded by its fuel
    (equipment_optimizer.operational_equipment_candidate); this is the same
    fact for the lantern whose fuel the player is not shown.
    """
    remembered = getattr(policy, _SEEN_OUT, None)
    return (
        remembered is not None
        and getattr(item, "is_lantern", False)
        and not getattr(item, "known", True)
        and _lantern_identity(item) == remembered
    )


def known_fuel_floor(policy, snapshot) -> int | None:
    """The least fuel the worn unidentified lantern can hold, if known."""
    lantern = _worn_lantern(snapshot)
    memory = getattr(policy, _MEMORY, None)
    if lantern is None or lantern.known or memory is None or memory[0] != _lantern_identity(lantern):
        return None
    burnt = max(0, snapshot.turn - memory[1]) // HENGBAND_TURNS_PER_TICK
    return max(0, LANTERN_FULL_FUEL - burnt - _taken(memory))


def refill_known_unneeded(policy, snapshot) -> bool:
    """Whether the player knows the lantern still holds more than a refill's worth."""
    floor = known_fuel_floor(policy, snapshot)
    return floor is not None and floor > LANTERN_REFILL_FUEL


def unidentified_lantern_out(snapshot) -> bool | None:
    """Whether the player sees the worn lantern no longer lighting them.

    None when the board exports neither light fact (older protocols).
    """
    if snapshot.light_radius is None and snapshot.can_see_own_grid is None:
        return None
    return snapshot.light_radius == 0 or snapshot.can_see_own_grid is False


def q34_worn_lantern(snapshot):
    """The worn unidentified Q34 lantern, in town or on a floor
    (policy_supply._town_q34_lantern wears it in town)."""
    lantern = _worn_lantern(snapshot)
    if lantern is None or lantern.known or not q34_item_tagged(lantern):
        return None
    return lantern


def q34_worn_lantern_lit(policy, snapshot) -> bool:
    """Whether the player sees fuel in the worn Q34 lantern: it lights them, or,
    on a board without the light facts, a 「ランプの油は一杯だ。」 since leaves some.

    A board that shows the lantern out wins over the remembered refill: on a
    floor a light-eating monster empties it unseen by the burn count (n1-c
    life-085's red jelly, tests/test_survival2_1101_recorded.py), and the walk
    home must not take the dark lantern for a lit one.
    """
    if q34_worn_lantern(snapshot) is None:
        return False
    out = unidentified_lantern_out(snapshot)
    if out is not None:
        return not out
    floor = known_fuel_floor(policy, snapshot)
    return floor is not None and floor > 0


def q34_worn_lantern_out(policy, snapshot) -> bool:
    """Whether the worn Q34 lantern shows no fuel: the oil sale's lantern."""
    return (q34_worn_lantern(snapshot) is not None
            and not q34_worn_lantern_lit(policy, snapshot))
