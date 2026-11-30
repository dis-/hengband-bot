"""A continuing unseen attack's area that holds every way on from the player's side: wait it out.

While an unseen attack continues (policy ``_in_unseen_attack_area``: the retreat is armed on this
floor, or its last hit is inside UNSEEN_LOOT_QUIET_TURNS), every walk keeps out of the half plane
behind the hit (``_walk_veto``, owner 2026-10-06 「後ずさりは今のまま・拾いを諦める」, the Angband 30F
loop of 2026-10-20).  The area lifts by itself: the quiet window passes, or a new hit re-arms the
unseen retreat, which owns the way out.  Where the area is what walls the player's side off from
the rest of the floor, the explore finds nothing, and the idle fallback's wander paced the side
until the loop detector.

n1-c life-227 (Zombie Magic-Eater Lv 33, Castle 29F, 2026-11-30 14:30:37, turn 3273703): an
Anaguma tunnel dug north from (27,27) for 赤オクタロック (race 1410, FRIENDS) ended at (19,27).
「何かが矢を放った。」 at (24,28) armed the retreat with the direction (-1,-1); its choke at (23,27)
retired at once (no damage to hold for: ``_unseen_choke_hold_active``), but the area -- every cell
with y + x >= 52, the tunnel's mouth (25,27) and the whole floor past it -- stayed for the quiet
window.  The explore had no frontier on the tunnel's side, the detection found no door there, and
``stuck:wander`` walked (19,27)-(23,27) three times between the octoroks' arrivals until the loop
detector stopped the bot 167 game turns after the hit.

The answer here is the wait the unseen retreat's own choke takes (``unseen:choke-wait``): no move,
no opener (a dig, Stone to Mud, a Teleportation or a Recall answers a veto that stays, retreat_enclosure;
this one ends with the window), until the area lifts and the explore walks on, or a hostile shows
and the ladders above answer it.  Bounded by UNSEEN_LOOT_QUIET_TURNS after the last hit; no new
number.
"""

from __future__ import annotations

from hengbot.policy_constants import WAIT_KEY

REASON = "unseen:area-wait"


def seals(policy, snapshot) -> bool:
    """The player stands outside a continuing unseen attack's area, and the ground past it -- the
    walkable cells reached only through the area -- holds an explore frontier or a known down
    stair: the area is what holds the way on.  Only asked where no explore goal was found (the idle
    fallback)."""
    if snapshot.in_town or snapshot.floor_key[2] != 0:
        return False
    start = snapshot.player.position
    if policy._in_unseen_attack_area(snapshot, start):
        return False   # inside it the unseen retreat owns the way out
    reach, stack, gates = {start}, [start], set()
    while stack:
        for neighbour in policy._walkable_neighbors(snapshot, stack.pop()):
            if neighbour in reach:
                continue
            if policy._in_unseen_attack_area(snapshot, neighbour):
                gates.add(neighbour)
                continue
            reach.add(neighbour)
            stack.append(neighbour)
    past, stack = set(gates), list(gates)
    while stack:
        position = stack.pop()
        if position in policy._remembered_downstairs or policy._is_remembered_frontier(snapshot, position):
            return True
        for neighbour in policy._walkable_neighbors(snapshot, position):
            if neighbour not in reach and neighbour not in past:
                past.add(neighbour)
                stack.append(neighbour)
    return False


def key(policy, snapshot) -> str | None:
    """The wait while the area holds the way on (``seals``), else None."""
    if snapshot.player.recalling or not seals(policy, snapshot):
        return None
    policy.last_reason = REASON
    return WAIT_KEY
