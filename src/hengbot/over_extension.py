"""The over-extended dive streak: the evidence the empty-dive valve switches on.

One judgement per finished normal dive (``policy_observation._observe``), read
by the valve in town (``EMPTY_DIVE_LIMIT`` dives in a row switch to a
shallower already-entered dungeon, ``_pick_alternate_dungeon``):

- a real haul (more than ``OVEREXTEND_LOOT_MAX`` items worth bringing back: acquired on the
  dive and still carried, not junk, at its town arrival, ``dive_haul``; owner 2026-11-15
  「持ち帰るべき有効な品を5つ以上拾う、に条件を引き上げる。壊す、捨てる品をカウントしない。」)
  clears the streak;
- else at least ``OVEREXTEND_EMERGENCY_MIN`` emergency escapes of the dive advance it (the
  dive's total, ``escape_count.dive_total``: the return's count is per floor since owner
  2026-11-11, this judgement keeps counting the whole dive; the emergency *Destruction* decisions
  count with them since 2026-11-29, ``escape_count.destruction``);
- else a guardian bounce (the return this dive started on a guardian floor
  the kit cannot pass) advances it and the guardian-bounce count;
- else the streak holds: a lone quiet dive neither advances nor resets it.

A character held at Angband 50F+ (angband_hold) is switched to no other dungeon; its streak
lowers Angband's cap instead (overextend_ceiling, ``HELD_DIVE_LIMIT`` dives).

Owner 2026-11-01 (#47 D57, memory d57-survival-answers-decision-20261101,
question 6): 「代わりのダンジョンも数える」 -- the emergency escapes of a dive of
the over-extension alternate count as they do for the main target.  While
Angband's recall is unlocked the main target is Angband and the alternate's
dives (the Labyrinth of n1-c life-084/085) were judged on the guardian
bounce alone, so repeated emergency escapes there never moved the character
shallower.

Owner 2026-11-01 (#47, answer 5 「緊急の逃げも数える」): a conquest target's
dives after Angband is unlocked count their emergency escapes too, so every
judged dive does.  The esp-threat return (``esp-threat:leave-recall``) is no
emergency escape (EMERGENCY_ESCAPE_REASONS) and stays uncounted (answer 6).

Supervisor 2026-12-17 (finale-overextend-ceiling-1217, n1-d life-012): two kinds of dive are no
evidence for the streak.

- The finale's expedition (finale_prep ``lifted`` on a board of the dive, ``EXPEDITION``): it goes
  down for the battle and collects nothing on purpose, so it neither advances nor clears the
  streak.  The mark is taken while the dive runs (``note_board``): the town arrival that ends the
  dive has already dropped ``lifted`` (finale_prep ``observe`` runs in policy ``choose_key`` before
  ``_observe`` judges the dive).
- For a character held at Angband 50F+ (angband_hold ``held``) the streak lowers Angband's cap
  (overextend_ceiling), so another dungeon's emergencies say nothing about Angband's depth and do
  not advance it.  Its haul still clears and its guardian bounce still advances (the guardian
  valve's evidence, as before).

Coordinator 2026-12-26 (n1-a life-550): for a held character a dive whose return was started by
something its depth did not cause (``UNRELATED_RETURNS``: the pack full, hunger, the light) does not
advance the streak either -- what it kept was bounded by the slots it left town with, and the
recall depth moves only for a dive the depth ended.  Its haul still clears.
"""

from __future__ import annotations

from hengbot import escape_count
from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy_constants import OVEREXTEND_EMERGENCY_MIN, OVEREXTEND_LOOT_MAX

# The dive in progress went down on the finale's expedition (a VISIT field beside ``_dive_dungeon``:
# a process restarted mid-dive judges no dive, policy_observation).
EXPEDITION = "_dive_expedition"

# The return triggers (policy_town ``_should_start_town_return``) the dive's depth does not cause.
# The supplies the escapes spend (recall, teleport, cures, *Destruction*) are not among them.
UNRELATED_RETURNS = frozenset({"pack-full", "food-hungry", "light-low", "no-light", "light-empty"})


def start_dive(policy) -> None:
    """A fresh dive begins: no expedition seen yet."""
    setattr(policy, EXPEDITION, False)


def note_board(policy) -> None:
    """A board of the dive in progress: mark it the expedition's while the finale's cap is lifted."""
    from hengbot import finale_prep  # import cycle
    if finale_prep.lifted(policy):
        setattr(policy, EXPEDITION, True)


def judge_dive(policy, snapshot=None, *, guardian_bounce: bool, dungeon_id: int | None = None) -> None:
    """Advance, clear or hold ``_target_empty_dives`` for the dive of ``dungeon_id`` that just
    ended (``snapshot``: the town board that ended it)."""
    if getattr(policy, EXPEDITION, False):
        return
    # A held character's dive that says nothing about Angband's depth: another dungeon's, or one
    # its depth did not end.
    no_evidence = False
    if snapshot is not None and dungeon_id is not None and (
            dungeon_id != DUNGEON_ANGBAND
            or getattr(policy, "_last_return_trigger", None) in UNRELATED_RETURNS):
        from hengbot import angband_hold  # import cycle (angband_hold -> alternate_lease)
        no_evidence = angband_hold.held(policy, snapshot)
    if getattr(policy, "_dive_kept_loot", 0) > OVEREXTEND_LOOT_MAX:
        policy._target_empty_dives = 0
        policy._guardian_bounce_dives = 0
    elif not no_evidence and escape_count.dive_total(policy) >= OVEREXTEND_EMERGENCY_MIN:
        policy._target_empty_dives += 1
    elif guardian_bounce:
        # Uncounted, a guardian we cannot yet beat flip-flops town<->guardian
        # forever, burning ~2 recall scrolls a round trip (live: Labyrinth,
        # recall 9 -> 0); the valve releases the conquest latch instead.
        policy._target_empty_dives += 1
        policy._guardian_bounce_dives = getattr(policy, "_guardian_bounce_dives", 0) + 1
