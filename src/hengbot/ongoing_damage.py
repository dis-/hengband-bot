"""Damage that goes on: the one answer to "is the player still being hurt here?".

The rest choosers (ladder_rest ``key``, the low-HP walk gate's rest in policy
``_low_hp_walk_gate``, recall_wait_rest ``calm``) asked only "was HP lost since the last board"
(``_took_damage``).  A rest is ended by the first damage (player/player-damage.cpp:308 disturbs),
so under a loss that comes once a game tick the boards alternate: the board after a hit sees the
loss and waits, the board after the wait sees none and rests, the rest is broken by the next tick,
and so on until death.

n1-b life-429 (Klackon Magic-Eater Lv42, max HP 694, Angband 89F, 2026-12-05 22:09, build
bot-a853b568c): its *Destruction* at (12,12) left the player on the deep lava pool (terrain 85;
hp-mp-processor.cpp deals a damaging terrain's loss once every TURNS_PER_TICK = 10 game turns,
world-turn-processor.cpp:72-92), the Word of Recall was read, and from HP 393 the decisions
alternated ``rest`` and ``emergency:wait`` 35 times, HP 393 -> 27 -> dead, 23-31 a tick (fire
resisted).  The step off the lava was chosen on every board (damaging_ground ``step_off_key``)
and then overwritten by the walk gate.

An episode starts with a loss on a floor and keeps the HP before it (the mark).  It ends when the
HP is back at the mark, the floor changes, or QUIET_GAME_TURNS pass with no loss.  ``ongoing``
holds while the episode has broken a rest (a loss on the board after a rest was sent, the HP below
the HP the rest started at) and the HP is still below the mark: the rest is not sent again, and the
standstill's answer is the step off, the cure or the heal.  The first rest after a fight is never
refused (no rest broken yet).  ``lethal``: the loss goes on so, or the player stands on ground that
hurts (damaging_ground ``hurts_here``: a loss every game tick, whatever was sent before it; n1-d
life-020 below), and LETHAL_LOSSES more losses of the episode's
largest would kill: the Healing reserve (healing_reserve ``prefer_cheaper``) gives way there as it
does on the instant-death board, and the waits that stand still (the recall wait, recall_wait_rest
``key``; the walk gate's and the emergency ladder's last ``emergency:wait``) drink the heal first
(``heal_key``: Healing, *Healing* or Life also cure poison and cuts, spells-status.cpp:389-411).

n1-d life-020 (Zombie Magic-Eater Lv37, max HP 639, Angband 64F, 2026-12-24): a walk the low-HP gate
stopped on a deep poison swamp became ``emergency:wait``, 12 boards, 20-35 a tick from HP 300 to
death; no rest was sent, so none was broken, and its 9 Healing stayed in the finale's reserve.
"""
from __future__ import annotations

from hengbot.item_reservation import reserved_item_command
from hengbot.policy_constants import REST_MACRO

HEAL_REASON = "item:heal-ongoing-damage"
EPISODE = "_damage_episode"   # (floor_key, mark HP, last loss game turn, largest loss, rest broken)
REST_SENT = "_damage_rest_sent"  # (floor_key, HP) of the decision that sent the rest, else None
# hp-mp-processor.cpp's terrain, poison and cut losses come once a game tick (TURNS_PER_TICK, 10
# game turns, system/gamevalue.h:13); a monster at speed -10 (5 energy a game turn) acts every 20.
# Three ticks with no loss end the episode.
QUIET_GAME_TURNS = 30
# The heal may wait while LETHAL_LOSSES more of the episode's largest loss leave the player alive:
# one more decision for a step or a cure that fails, and the one in which the potion is drunk.
LETHAL_LOSSES = 3


def _episode(policy, snapshot):
    episode = policy.__dict__.get(EPISODE)
    if episode is None or episode[0] != snapshot.floor_key:
        return None
    return episode


def observe(policy, snapshot) -> None:
    """Start, extend or end the episode from this board's loss (policy_observation ``_observe``,
    after ``_took_damage`` and ``_last_damage_amount``)."""
    episode = _episode(policy, snapshot)
    rest = policy.__dict__.get(REST_SENT)
    hp = snapshot.player.hp
    if snapshot.in_town:
        episode = None
    elif policy._took_damage:
        loss = policy._last_damage_amount
        broken = (episode is not None and episode[4]) or (
            rest is not None and rest[0] == snapshot.floor_key and hp < rest[1])
        episode = (snapshot.floor_key,
                   episode[1] if episode is not None else hp + loss,
                   snapshot.turn,
                   max(loss, episode[3] if episode is not None else 0),
                   broken)
    elif episode is not None and (hp >= episode[1]
                                  or snapshot.turn - episode[2] > QUIET_GAME_TURNS):
        episode = None
    setattr(policy, EPISODE, episode)


def note_decision(policy, snapshot, key) -> None:
    """Remember whether this decision sent the rest (policy ``choose_key``'s last word)."""
    setattr(policy, REST_SENT,
            (snapshot.floor_key, snapshot.player.hp) if key == REST_MACRO else None)


def ongoing(policy, snapshot) -> bool:
    """A rest was broken by a loss in this episode and the HP is still below the mark."""
    episode = _episode(policy, snapshot)
    return episode is not None and episode[4] and snapshot.player.hp < episode[1]


def lethal(policy, snapshot) -> bool:
    """The loss goes on (``ongoing``, or an episode's on ground that hurts: the module docstring)
    and LETHAL_LOSSES more of the episode's largest loss reach the HP."""
    from hengbot import damaging_ground  # import cycle at load

    episode = _episode(policy, snapshot)
    if (episode is None or snapshot.player.hp >= episode[1]
            or not (episode[4] or damaging_ground.hurts_here(policy, snapshot))):
        return False
    return snapshot.player.hp <= LETHAL_LOSSES * _episode(policy, snapshot)[3]


def heal_key(policy, snapshot) -> str | None:
    """On a ``lethal`` board, the heal before a standstill: the smallest Healing-family potion
    carried (policy ``_find_heal_potion``) through healing_reserve ``answer`` (its absorbed cast
    when castable), with HEAL_REASON; else None."""
    if not lethal(policy, snapshot):
        return None
    from hengbot import healing_reserve  # import cycle at load
    cast, potion = healing_reserve.answer(
        policy, snapshot, policy._find_heal_potion(snapshot, expected_damage=1))
    if cast is not None:
        return cast
    if potion is None:
        return None
    policy.last_reason = HEAL_REASON
    return reserved_item_command(policy, snapshot, "quaff", potion)
