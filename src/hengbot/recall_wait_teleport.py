"""While Word of Recall counts down: the self-teleport only on 即死 or with a T1 in the line of fire.

Owner 2026-11-15 (n1-a life-525, a Lv40 warrior on ガラスの城 49F, 21:05): after the Recall was
read the character read ten Teleportation scrolls in about twelve decisions, the last ones at
full HP on T3 boards (the threat-tier memory held the earlier group T1's leave), and the last
one landed beside the sleeping 『スマウグ』, a storm and 『ウリエル』.  The owner's answer,
verbatim: 「即死か射線の通る T1 だけ・残り少なければ即死だけ」.

``withheld``: on a floor where the tiers act (threat_tiers.acts_here: not in town, a store, the
arena, the wilderness or an approved quest plan's floor, whose own order stands) while the
player's Recall counts down (``player.recalling``), the self-teleport -- Teleportation and
Phase Door scrolls, the Staff of Teleportation, the absorbed Teleportation, the set
deep_teleport governs -- is offered only

* on the 即死 board (threat_tiers.instant_death of the engagement, design 3.1), or
* when a T1 remembered on this floor visit and not on the board, asleep or awake, reaches the HP
  at the player's cell (t1_spell_range ``remembered_danger``, at every depth; supervisor
  2026-12-20, n1-b life-463 49F: the Detect Evil showed 『ウートガルザ・ロキ』 asleep 8 cells off
  for one board, its breath 445 against HP 390-471, and every board of the countdown withheld
  the 12 scrolls until the unseen breath killed it): the remembered monsters counted into 即死, or
* when the engagement's monsters with a line of fire are T1 by
  themselves on this board: ``threat_tiers.assess`` of them, the raw reading, never the decided
  side the tier memory holds (the memory's group T1 is what read the scrolls at full HP), as
  threat_tiers ``cannot_win`` reads T1 (an undecided tier whose damage lower bound reaches the HP
  counts, owner 2026-11-08 「勝てないと分かれば離脱」; owner 2026-11-17 maintainability review Q6
  「含める」: until then only ``tier == T1``);

  the line of fire is the danger reading (line_of_fire ``danger``: an awake monster
  does not see an unknown grid as a wall, as deep_teleport ``fire_p95`` reads it since 11-15),
  owner 2026-11-17 (maintainability review Q5, verbatim 「危険の判定は危険用に揃える」); until
  then the escape count's stricter line_of_fire.counting;

and with ``FEW_SCROLLS`` Teleportation scrolls or fewer carried (「残り少なければ」) only on the
即死 board.  Teleport Level, Word of Recall and the stairs are not covered (deep_teleport's
reading of the owner's 「テレポート」, 2026-11-14).

Where it is withheld the finders do not offer the self-teleport (deep_teleport ``no_means``,
the one predicate every finder of the self-teleport asks), so the ladder acts as it does
without one: the flee walk, the fight, the heal, the wait for the Recall.  A read that still
reaches deep_teleport's ``substitute`` (none is known) is refused with a search turn under
``HOLD_REASON``.  The decision record carries ``{"branch": BRANCH}`` (deep_teleport ``report``).
"""

from __future__ import annotations

from hengbot import game_messages, line_of_fire, threat_projection
from hengbot.item_reservation import decision_memo

FEW_SCROLLS = 3  # the owner's 「残り少なければ」 (Teleportation scrolls carried)
# Owner 2026-11-21 (verbatim, LOCKED) 「破壊が使えるなら破壊を優先。なければテレポート。」, the answer to
# acting while Recall counts down when one unseen attacker's observed hit takes a third of the
# maximum HP or more (n1-c life-218, Castle 48F: unseen mana breaths of 246-266 at max HP 674).
# Supervisor 2026-12-03: a fifth (20 percent) of the maximum HP a player turn, on every board where
# the tiers act, the hit standing for the following player turns (threat_projection
# ``unseen_pressure``).  n1-c life-228 (Angband 94F): 遍在する意識『岩倉玲音』, never on the board, took
# 220 and 209 of the HP 990 (22 and 21 percent) during the Recall's countdown, under the third's
# 330, and the 45 absorbed *Destruction*s and 40 Teleportation scrolls stayed unused until its time
# stop killed the character at HP 589; a small heal (Cure Light Wounds) was cast twice instead.
# Coordinator 2026-12-19: the fifth is of the standing hits summed (threat_projection
# ``unseen_pressure_sum``), not of one hit.  n1-c life-243 (Angband 49F, max HP 449): an unseen
# archer's 65 and 33 after the Recall was read, each under 89.8, killed it with 13 scrolls.
BIG_HIT_SHARE = 5
BIG_HIT_SUFFIX = ":recall-wait-unseen"
# (floor key, game turn) of the last *Destruction* seen to land (destruction_use ``FLASH``) on the
# floor visit: the unseen pressure's hits before it are answered by it (``_answer``).
LANDED = "_recall_wait_unseen_landed"
FRESH, ANSWERED, HIT_AGAIN = "fresh", "answered", "hit-again"
BIG_HIT_TELEPORT_REASON = "emergency:teleport"
BRANCH = "recall-wait-teleport:withheld"
HOLD_REASON = "recall-wait-teleport:hold"
NOTE = "_recall_wait_teleport_withheld"   # the turn the finders held the teleport back on
# The turn ``big_unseen_hit`` held only on the summed hits (coordinator 2026-12-19), counted in the
# decision record as SUM_BRANCH (``report``).
SUM_BRANCH = "recall-wait-teleport:unseen-sum"
SUM_NOTE = "_recall_wait_unseen_sum"
# The turn ``withheld`` offered the teleport only for a remembered T1 (supervisor 2026-12-20,
# t1_spell_range ``remembered_danger``), counted in the decision record as REMEMBERED_BRANCH.
REMEMBERED_BRANCH = "recall-wait-teleport:remembered-t1"
REMEMBERED_NOTE = "_recall_wait_remembered_t1"
_BUSY = "_recall_wait_teleport_busy"      # the predicate is being computed (re-entry)


def applies(policy, snapshot) -> bool:
    from hengbot import threat_tiers  # import cycle

    return snapshot.player.recalling and threat_tiers.acts_here(policy, snapshot)


def _t1_in_fire(policy, snapshot, hostiles) -> bool:
    from hengbot import threat_tiers  # import cycle

    in_fire = [monster for monster in hostiles if line_of_fire.danger(policy, snapshot, monster)]
    return bool(in_fire) and threat_tiers.cannot_win(threat_tiers.assess(policy, snapshot, in_fire),
                                                     snapshot.player.hp)


def withheld(policy, snapshot) -> bool:
    """The self-teleport is not offered on this board (the module docstring).  Pure, memoised
    for the decision; False while it is being computed (a finder asked from inside)."""
    if getattr(policy, _BUSY, False) or not applies(policy, snapshot):
        return False

    def compute():
        from hengbot import t1_spell_range, threat_tiers  # import cycle

        capture = policy.__dict__.pop("_claim_target_capture", None)
        setattr(policy, _BUSY, True)
        try:
            hostiles = threat_tiers.engagement(policy, snapshot)
            if threat_tiers.instant_death(policy, snapshot, hostiles).holds:
                return False
            # Supervisor 2026-12-20: a remembered T1 that reaches the HP here is 即死 too.
            if t1_spell_range.remembered_danger(policy, snapshot) >= snapshot.player.hp:
                setattr(policy, REMEMBERED_NOTE, snapshot.turn)  # the decision record (``report``)
                return False
            # With nobody in view the unseen attacker's evidenced loss is the 即死 reading: the
            # tiers' correction counts it only beside a visible hostile (threat_projection
            # ``unseen_correction``).  n1-c life-218 (Castle 48F, 2026-11-21 21:35:39): an unseen
            # mana breather's 246 at HP 132 withheld the 13 Teleportation scrolls, and the next
            # breath killed it while its Recall counted down.
            if not hostiles and threat_projection.unseen_loss(policy, snapshot) >= snapshot.player.hp:
                return False
            if big_unseen_hit(policy, snapshot):
                return False
            if policy._count_teleport_scrolls(snapshot) <= FEW_SCROLLS:
                return True
            return not _t1_in_fire(policy, snapshot, hostiles)
        finally:
            setattr(policy, _BUSY, False)
            if capture is not None:
                policy._claim_target_capture = capture
    held = decision_memo(policy, "recall_wait_teleport.withheld", snapshot, None, compute)
    if held:
        setattr(policy, NOTE, snapshot.turn)
    return held


def pressure_applies(policy, snapshot) -> bool:
    """A dungeon floor where the tiers act (threat_tiers ``acts_here``), Recall counting down or
    not (supervisor 2026-12-03: the unseen attacker's hit is answered wherever it is taken; the
    owner's 2026-11-21 answer was asked for the Recall's countdown)."""
    from hengbot import threat_tiers  # import cycle

    return not snapshot.in_town and threat_tiers.acts_here(policy, snapshot)


def big_unseen_hit(policy, snapshot) -> bool:
    """An unseen attacker's observed hits standing on this board (this board's and the last
    player turns', threat_projection ``unseen_pressure_sum``) take a BIG_HIT_SHARE-th of the
    maximum HP or more together, or one of them (``unseen_loss``) reaches the HP (the 即死 reading
    of ``withheld``), on a board ``pressure_applies`` to.  The self-teleport is offered on it at every depth (deep_teleport ``allows``: the hit that
    reached the player stands for the line of fire of the 2026-11-14 rule)."""
    if not pressure_applies(policy, snapshot):
        return False
    loss = threat_projection.unseen_loss(policy, snapshot)
    # Coordinator 2026-12-19 (n1-c life-243, Angband 49F, 65 then 33 of max HP 449 while Recall
    # counted down): the fifth is read on the standing hits summed (threat_projection
    # ``unseen_pressure_sum``), the same BIG_HIT_SHARE; the HP reading stays one hit's.
    summed = threat_projection.unseen_pressure_sum(policy, snapshot)
    player = snapshot.player
    if loss <= 0:
        return False
    if loss * BIG_HIT_SHARE >= player.max_hp or loss >= player.hp:
        return True
    if summed * BIG_HIT_SHARE >= player.max_hp:
        setattr(policy, SUM_NOTE, snapshot.turn)  # the decision record (``report``)
        return True
    return False


def _answer(policy, snapshot) -> str:
    """How the standing unseen hits stand against the floor's last landed *Destruction*:
    ``ANSWERED`` (it landed after the latest hit: the circle around the player was cleared and
    walled, so the wait goes on until the attacker hits again), ``HIT_AGAIN`` (a hit came on or
    after it: the attacker is outside the circle with a line of fire still), else ``FRESH``."""
    hits = threat_projection.pressure_hits(policy, snapshot)
    landed = getattr(policy, LANDED, None)
    if not hits or landed is None or landed[0] != snapshot.floor_key:
        return FRESH
    turns = [turn for turn, _loss in hits]
    if landed[1] > max(turns):
        return ANSWERED
    # A landing before every standing hit answered none of them (an earlier use on the floor).
    return HIT_AGAIN if min(turns) < landed[1] else FRESH


def big_hit_key(policy, snapshot) -> str | None:
    """Owner 2026-11-21 「破壊が使えるなら破壊を優先。なければテレポート。」: on a ``big_unseen_hit``
    board, *Destruction* around the player (destruction_use ``key``, its means and success rules;
    the unseen attacker is in no known cell, so any cell of the circle is the threat's), else the
    self-teleport; the Recall keeps counting down after either.

    Supervisor 2026-12-03: the answer stands on the boards after the hit too (``unseen_pressure``),
    blind as well (the absorbed Teleportation or the staff, threat_tiers ``blind_teleport_key``;
    the ``m`` command refuses only confusion, cmd-magiceat.cpp:463), and before any cure or heal
    of the ladder below (n1-c life-228 cast Cure Light Wounds for the blindness of the 220 and
    209 hits).  Once a *Destruction* has landed after the latest hit (``ANSWERED``) nothing is
    asked until the attacker hits again; a hit on or after it (``HIT_AGAIN``: it stands outside
    the circle) is answered by the self-teleport first, *Destruction* again only without one.

    Coordinator 2026-12-25: blind with neither, the last resort is the absorbed *Destruction* at any
    success (destruction_use ``last_resort_key``), after the ladder's HP recovery potion."""
    from hengbot import destruction_use, status_cure  # import cycle
    if not big_unseen_hit(policy, snapshot):
        return None
    answer = _answer(policy, snapshot)
    if answer == ANSWERED:
        return None
    if answer == FRESH:
        used = destruction_use.key(policy, snapshot, in_range=lambda *_args: True,
                                   suffix=BIG_HIT_SUFFIX)
        if used is not None:
            return used
    teleport = _teleport_key(policy, snapshot)
    if teleport is not None:
        return teleport
    if answer == HIT_AGAIN:
        used = destruction_use.key(policy, snapshot, in_range=lambda *_args: True,
                                   suffix=BIG_HIT_SUFFIX)
        if used is not None:
            return used
    # Coordinator 2026-12-25 (n1-d life-021, Angband 29F): blind with no other means, the absorbed
    # *Destruction* below 80% as the last resort (destruction_use ``last_resort_key``), but the
    # HP recovery potion the emergency ladder drinks on this board stays first.
    if status_cure.heals_first(policy, snapshot):
        return None
    return destruction_use.last_resort_key(policy, snapshot, suffix=BIG_HIT_SUFFIX)


def _teleport_key(policy, snapshot) -> str | None:
    """``big_hit_key``'s self-teleport: a readable Teleportation scroll, else blind the absorbed
    Teleportation or a carried Staff of Teleportation (threat_tiers ``blind_teleport_key``)."""
    from hengbot import threat_tiers  # import cycle

    # Owner 2026-11-14 (line_of_fire): the unseen hit that reached the player stands for the line
    # of fire of the escape's cause.
    line_of_fire.note(policy, snapshot, line_of_fire.known_causes(snapshot), proof=True)
    scroll = policy._escape_scroll(snapshot, teleport_only=True)
    if scroll is not None:
        return policy._issue_emergency_consumable(snapshot, scroll, BIG_HIT_TELEPORT_REASON)
    return threat_tiers.blind_teleport_key(policy, snapshot, BIG_HIT_TELEPORT_REASON)


def observe(policy, snapshot) -> None:
    """Every decision: the note is the decision's own; a *Destruction* landing on this board
    (destruction_use ``FLASH``) is remembered for the floor visit (``_answer``)."""
    from hengbot import destruction_use  # import cycle

    setattr(policy, NOTE, None)
    setattr(policy, SUM_NOTE, None)
    setattr(policy, REMEMBERED_NOTE, None)
    landed =getattr(policy, LANDED, None)
    if landed is not None and landed[0] != snapshot.floor_key:
        setattr(policy, LANDED, None)
    if game_messages.shows(snapshot.messages, destruction_use.FLASH):
        setattr(policy, LANDED, (snapshot.floor_key, snapshot.turn))


def report(policy) -> dict | None:
    """The decision record's field, when the finders held the teleport back, else when the big
    hit held only on the summed hits (SUM_BRANCH), else when a remembered T1 alone offered the
    teleport (REMEMBERED_BRANCH)."""
    turn = getattr(policy, NOTE, None)
    if turn is not None:
        return {"branch": BRANCH, "turn": turn}
    turn = getattr(policy, SUM_NOTE, None)
    if turn is not None:
        return {"branch": SUM_BRANCH, "turn": turn}
    turn = getattr(policy, REMEMBERED_NOTE, None)
    return None if turn is None else {"branch": REMEMBERED_BRANCH, "turn": turn}
