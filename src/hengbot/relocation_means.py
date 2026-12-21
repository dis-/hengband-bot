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
"""

from __future__ import annotations

from hengbot import deep_teleport, me_absorbed_substitutes, me_capability, quest_no_teleport
from hengbot.me_staff_sequence import cast_blocked
from hengbot.model import SV_SCROLL_TELEPORT, TVAL_SCROLL, InventoryItem


class AbsorbedMeans(InventoryItem):
    """The absorbed Teleportation standing where a Teleportation scroll is read: the scroll's
    tval/sval so the escape rules read it as that scroll; never a pack stack."""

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


def absorbed_reliable(policy, snapshot) -> bool:
    """The absorbed Teleportation's success now is at the reliability line or above."""
    from hengbot import destruction_use  # import cycle

    success = destruction_use.absorbed_success(policy, snapshot, me_absorbed_substitutes.TELEPORTATION)
    return success is not None and success >= me_capability.RELIABLE_MIN_SUCCESS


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
