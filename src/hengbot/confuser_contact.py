"""Leave a faster confuser before its blow lands (owner 2026-11-14 「混乱する前に離れるだけ」).

n1-b life-392 (2026-11-13 19:52, オークの洞窟19階, Lv20, no resist_conf): a
<スラーネッシュ>の女悪魔 (race 319, speed +10, two CLAW CONFUSE blows) stood two cells away
at full HP (turn 1124309) and the summoner shot (``summoner:ranged-kill``) traded a bolt with
it.  Its claws confused the player on that and every following board: a confused player
cannot read (cmd-read.cpp do_cmd_read_scroll: cmd_limit_confused) nor use an absorbed power
(cmd-magiceat.cpp: cmd_limit_confused), so the 13 Teleportation scrolls stayed unread, the
cure potions ran out and the character died there.

Owner 2026-11-14 (the question of that death, option C only): without resist_conf and not
yet confused, when a monster faster than the player (threat_projection.adjusted_speed, the
threat tiers' comparison) whose blows confuse can reach the player before its next action
(paralyzer_contact.in_contact, the game's energy arithmetic), read Teleportation to leave
instead of trading shots.  Once confused the current behaviour stands (the cures until they
run out, then the fight).  The leave is the player's own teleport and nothing else
(teleport_follower.teleport_means): the Teleportation scroll first, as the decision says, else
the absorbed Teleportation, else a carried Staff of Teleportation; with none the rungs below
answer as today.  *Destruction* is not a leave and is not asked here.  A Phase Door is no
substitute (owner 2026-11-02 「ショートテレポートはテレポートの代替にならない」).

The rung stands in the emergency layer after the paralyzer prevention: below the emergency
ladder (the 即死 board and the tiers' rules answer there first) and above the summoner shots.
"""

from __future__ import annotations

from dataclasses import replace

from hengbot import ability_sources
from hengbot import paralyzer_contact, teleport_follower
from hengbot.threat_escape import STAFF_REASON_SUFFIX
from hengbot.threat_projection import _with_adjusted_speed, adjusted_speed

REASON = "status-threat:confuser-leave"
STAFF_REASON = REASON + STAFF_REASON_SUFFIX
CONFUSE_EFFECT = "CONFUSE"


def outpacing_confuser(policy, snapshot, monster) -> bool:
    """The one race test of this module: the player lacks resist_conf, and ``monster`` has a
    confusing blow (not NEVER_BLOW) and is faster than the player
    (threat_projection.adjusted_speed).  Asleep or awake: the callers add that."""
    if ability_sources.has_ability(snapshot.player, "resist_conf"):
        return False
    if adjusted_speed(monster) <= snapshot.player.speed:
        return False
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    if knowledge is None or "NEVER_BLOW" in knowledge.flags:
        return False
    return any(blow.effect == CONFUSE_EFFECT for blow in knowledge.blows)


def _reaches(policy, snapshot, monster) -> bool:
    """``monster``, awake, lands its blow before the player's next action
    (paralyzer_contact.in_contact at its adjusted speed)."""
    return paralyzer_contact.in_contact(policy, snapshot, _with_adjusted_speed(monster))


def confusers(policy, snapshot, hostiles) -> list:
    """The awake hostiles faster than the player whose confusing blow reaches it before its
    next action; none with resist_conf."""
    return [monster for monster in hostiles
            if not monster.asleep and outpacing_confuser(policy, snapshot, monster)
            and _reaches(policy, snapshot, monster)]


def sleeper_not_to_wake(policy, snapshot, monster) -> bool:
    """A sleeping confuser (``outpacing_confuser``) that, once awake, would land its blow before
    the player's next action: no shot wakes it (policy ``_sleeper_not_to_wake``).

    Supervisor 2026-12-07 (refining owner 2026-11-14 「混乱する前に離れるだけ」, under the owner's
    2026-12-02 freedom for in-game specs): n1-d life-003 (オークの洞窟19階, turn 667820) shot the
    sleeping <スラーネッシュ>の女悪魔 two cells off with the Powerful Activation; awake, she reached
    the player at once and confused it.  The awake rule (``confusers``, the leave) is unchanged."""
    return (monster.asleep and outpacing_confuser(policy, snapshot, monster)
            and _reaches(policy, snapshot, replace(monster, asleep=False)))


def _leave(policy, snapshot, hostiles) -> tuple[list, tuple] | None:
    """(the confusers, the teleport means) of the leave this board asks, else None: the one
    answer to "does the confuser leave take this board" (``leave_key`` and ``leaves``)."""
    threats = confusers(policy, snapshot, hostiles)
    if not threats or policy._relocation_refused(snapshot):
        return None
    means = teleport_follower.teleport_means(policy, snapshot)
    return None if means is None else (threats, means)


def leaves(policy, snapshot, monster) -> bool:
    """Whether the leave below takes this board for ``monster``: it is a confuser in contact and
    a teleport means is ready.

    The absorbed Teleport Away aimed at it (me_powers ``_unbeatable_in_range``, a rung above this
    one) gives way to the leave.  Owner 2026-11-12 「09-18 の決まりの巻物の手当てを今までどおり先に
    し、テレポート・アウェイはその後。」 (me_powers ``_status_rung_first``) and 2026-11-14 「混乱する前
    に離れるだけ」 (the Teleportation scroll first): a cast that fails leaves the confused player no
    read and no cast at all.  n1-d life-003 (2026-12-07 17:14, オークの洞窟19階,
    turn 667825): the same <スラーネッシュ>の女悪魔 stood beside the player at HP 204/214, the
    Teleport Away (84%) was cast instead of the 14 Teleportation scrolls, it failed, her claws
    confused the player on every board after and the character died there."""
    return _leave(policy, snapshot, [monster]) is not None


def leave_key(policy, snapshot, hostiles) -> str | None:
    """The player's own teleport (``teleport_means``) before the confuser's blow, else None.

    Once confused none is asked: ``teleport_means`` refuses a confused player (cmd-read.cpp,
    cmd-magiceat.cpp:463), so the cures and the fight below stay as they are."""
    leave = _leave(policy, snapshot, hostiles)
    if leave is None:
        return None
    threats, means = leave
    if means[0] == "scroll":
        policy.last_reason = REASON
        key = policy._read_key(snapshot, means[1])
    else:
        key = teleport_follower.device_teleport_key(policy, snapshot, means, REASON, STAFF_REASON)
    if key is not None:
        policy._declare_triggers(threats)
    return key
