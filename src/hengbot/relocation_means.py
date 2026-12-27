"""Which relocation means a rung reads now: the Teleportation scroll, or a sighted Magic-Eater's
absorbed Teleportation in its place (policy._escape_scroll asks ``relocation_choice``; policy._read_key
casts an ``AbsorbedMeans`` under the rung's reason with the cast suffix).

Coordinator 2026-12-16 (in-game decisions are the coordinator's since 2026-12-15), n1-c life-240
(Zombie Magic-Eater Lv33, HP 518, Angband 48F, 2026-12-16 21:17:12-15): ``sensed-t1:teleport``
read the last two Scrolls of Teleportation; the second landed among about 19 hostiles (predicted
2600-4100 against HP 453), and with no scroll left the ladder sent Teleport Away after Teleport
Away, a heal and a Heroism potion until the death six boards later, while the absorbed Staff of
Teleportation (``mAe``) held charges the whole time.  The absorbed power was cast only blind
(threat_escape.blind_teleport_key) and on Quest 33 (quest_summon_answer); 0 casts in the whole
logs of four lives against 162 Teleportation reads of that one life.

(a) Where a rung would read a relocation scroll (Teleportation, or Phase Door in its place) and
    no readable Teleportation scroll is left, a sighted, unconfused character casts the absorbed
    Teleportation if it has a charge.  The scroll's gates hold: the finders' refusals (a quest
    that forbids teleport, a refused relocation, the 50F+ rule's ``no_means``) are asked here, the
    followers (teleport_follower) in policy._escape_scroll before, and the 50F+ substitute
    (deep_teleport.scroll_substitute) and the anti-teleport piece in policy._read_key after,
    because ``AbsorbedMeans`` carries the Teleportation scroll's tval/sval.
(b) When the departure is not urgent (no awake hostile shown or detected can hurt the player
    before its next turn: the one-turn operational prediction is 0), the absorbed power goes
    first and the scroll is kept, if its success is at or above me_capability
    ``RELIABLE_MIN_SUCCESS``.  When it is urgent the scroll stays first (owner 2026-11-08: the
    means with the higher success first; a scroll never fails).

The blind cast stays threat_escape.blind_teleport_key's (a scroll is never readable blind).

The absorbed Rod of Recall (``absorbed_recall``, supervisor 2026-12-27, n1-d life-025) stands the
same way where a rung reads Word of Recall in a dungeon: policy ``_recall_in_hand`` finds it last,
after the scroll, the carried rod and the caster's spell.
"""

from __future__ import annotations

from hengbot import deep_teleport, me_absorbed_substitutes, me_capability, quest_no_teleport
from hengbot.me_staff_sequence import cast_blocked
from hengbot.model import SV_SCROLL_TELEPORT, SV_SCROLL_WORD_OF_RECALL, TVAL_SCROLL, InventoryItem


class AbsorbedMeans(InventoryItem):
    """The absorbed Teleportation (Recall) standing where a Teleportation (Word of Recall) scroll
    is read: the scroll's tval/sval so the rules read it as that scroll; never a pack stack."""

    @property
    def is_absorbed_means(self) -> bool:
        return True


def is_absorbed_means(item) -> bool:
    return bool(getattr(item, "is_absorbed_means", False))


NAME = "テレポートの杖（取り込み）"


def absorbed_teleportation(policy, snapshot) -> AbsorbedMeans | None:
    """The absorbed Teleportation as a relocation means now, else None: a power the ``m`` command
    casts on this board (sighted, unconfused: ``cast_blocked``) with a charge, under the scroll
    finders' refusals and the quests' absorbed-teleport ban (quest_no_teleport.forbids_absorbed)."""
    power = me_absorbed_substitutes.TELEPORTATION
    if (cast_blocked(snapshot) or not me_capability.has(policy, snapshot, *power)
            or me_capability.charges(policy, snapshot, *power) - casts_since_shown(policy) <= 0):
        return None
    if (quest_no_teleport.forbids_absorbed(policy, snapshot) or policy._relocation_refused(snapshot)
            or deep_teleport.no_means(policy, snapshot)):
        return None
    return AbsorbedMeans(slot="absorbed:staff:4", name=NAME, count=1, tval=TVAL_SCROLL,
                         sval=SV_SCROLL_TELEPORT, aware=True, known=True)


_CASTS = "_absorbed_teleport_casts"  # (shown staff list's turn, casts composed since it)


def _shown_turn(policy):
    shown = (getattr(policy, "_me_device_lists", None) or {}).get(me_absorbed_substitutes.TELEPORTATION[0])
    return None if shown is None else shown[0]


def casts_since_shown(policy) -> int:
    """The absorbed Teleportation's casts composed since the staff list was last shown (``cast_sent``):
    the shown count less these is what is left (a failed cast is counted too: fewer, never more)."""
    turn, casts = getattr(policy, _CASTS, None) or (None, 0)
    return casts if turn is not None and turn == _shown_turn(policy) else 0


def cast_sent(policy) -> None:
    """A cast of the absorbed Teleportation was composed: it is counted against the shown list
    (``casts_since_shown``), and the list is marked stale (me_device_attacks ``mark_stale``), so
    the next board's head reads it again (me_powers_refresh ``resume_read_key``, the browse ``bA``,
    no game time) and the count regenerated since is seen.  The shown count is what
    ``absorbed_teleportation`` reads, and a cast does not change it; with none left the
    Teleportation scroll is read in its place.

    n1-c life-246 (Zombie Magic-Eater Lv33, Angband 38F, 2026-12-22 00:38:02-09): the staff list
    shown at turn 2408974 held テレポート 12/12; the walled-off quest search's ladder cast ``mAe`` 13
    times (12 landings and one 「呪文をうまく唱えられなかった！」) on that count, and the 13th pick found
    the power empty: cmd-magiceat.cpp:409-412 prints 「その魔法は使用回数が切れている。」, erases it
    and asks again, so 「どの魔力を使いますか？」 stayed open (stuck-prompt)."""
    from hengbot import me_device_attacks  # import cycle
    setattr(policy, _CASTS, (_shown_turn(policy), casts_since_shown(policy) + 1))
    me_device_attacks.mark_stale(policy, {me_absorbed_substitutes.TELEPORTATION[0]})


def departure_urgent(policy, snapshot) -> bool:
    """Some awake hostile, shown or detected, can hurt the player before its next turn (the
    one-turn operational prediction, which reads reach, line of fire and speed)."""
    awake = [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile and not monster.asleep]
    return bool(awake) and policy._predicted_damage(snapshot, awake, turns=1) > 0


def absorbed_reliable(policy, snapshot, ident=me_absorbed_substitutes.TELEPORTATION) -> bool:
    """The absorbed power's (Teleportation's) success now is at the reliability line or above."""
    from hengbot import destruction_use  # import cycle

    success = destruction_use.absorbed_success(policy, snapshot, ident)
    return success is not None and success >= me_capability.RELIABLE_MIN_SUCCESS


RECALL_NAME = "帰還のロッド（取り込み）"
_RECALL_CAST = "_absorbed_recall_label"  # the label of the last absorbed Recall cast composed


def absorbed_recall(policy, snapshot) -> AbsorbedMeans | None:
    """The absorbed Rod of Recall as a dungeon's Word of Recall now, else None: a power the ``m``
    command casts on this board (``cast_blocked``), charged, its success at or above the
    reliability line (owner 2026-11-09).

    In a dungeon only, as the carried rod (policy ``_recall_rod_means``): there the rod's
    recall_player asks nothing but the recall-depth question the scroll's asks
    (cmd-zaprod.cpp:86-92, scroll-read-executor.cpp:153-154), while on the surface it opens
    choose_dungeon, which no cast answers.  A rod list a cast made stale counts no charge until it
    is shown again (me_powers_refresh ``resume_read_key``, the next board's head, no game time)."""
    from hengbot import me_device_attacks  # import cycle

    power = me_absorbed_substitutes.RECALL
    if (snapshot.dungeon_level <= 0 or cast_blocked(snapshot)
            or power[0] in me_device_attacks.stale_kinds(policy)
            or not me_capability.has(policy, snapshot, *power)
            or me_capability.charges(policy, snapshot, *power) <= 0
            or not absorbed_reliable(policy, snapshot, power)):
        return None
    return AbsorbedMeans(slot="absorbed:rod:3", name=RECALL_NAME, count=1, tval=TVAL_SCROLL,
                         sval=SV_SCROLL_WORD_OF_RECALL, aware=True, known=True)


def recall_cast(policy, snapshot) -> str | None:
    """policy ``_read_key`` of ``absorbed_recall``: the rod cast under the rung's reason with the
    suffix me_device_attacks_input answers its prompts for; its shown list is stale until read
    again."""
    from hengbot import me_device_attacks  # import cycle

    reason = (policy.last_reason or "relocation").removesuffix(me_absorbed_substitutes.CAST_SUFFIX)
    key = me_absorbed_substitutes.cast(policy, snapshot, me_absorbed_substitutes.RECALL, reason)
    if key is not None:
        setattr(policy, _RECALL_CAST, policy.last_reason)
        me_device_attacks.mark_stale(policy, {me_absorbed_substitutes.RECALL[0]})
    return key


def recall_rung(policy) -> str | None:
    """The rung whose Word of Recall the standing label cast as the absorbed rod, else None.  The
    next decision's observers (the escape count, conquest_budget, the stuck streak) read the
    previous decision's reason by its exact name: they read the scroll's."""
    label = policy.last_reason
    if not label or label != getattr(policy, _RECALL_CAST, None):
        return None
    return label.removesuffix(me_absorbed_substitutes.CAST_SUFFIX)


def relocation_choice(policy, snapshot, teleport):
    """The relocation means in place of ``teleport`` (the Teleportation scroll or the caster's
    stand-in the finder found, a Teleport Level scroll, else None): (a) the absorbed power when no
    Teleportation is found (a Teleport Level scroll leaves the floor; the decision names the
    Teleportation scroll), (b) the absorbed power before a carried Teleportation scroll when the
    departure is not urgent and it is reliable; else ``teleport``."""
    power = absorbed_teleportation(policy, snapshot)
    if power is None:
        return teleport
    if teleport is None or not teleport.is_teleport_scroll:
        return power
    if not departure_urgent(policy, snapshot) and absorbed_reliable(policy, snapshot):
        return power
    return teleport
