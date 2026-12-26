"""No arrival at 50F+ without the *Destruction* means by a trap door or a Teleport Level.

Owner 2026-11-22 (verbatim): 「上りの間は即死以外でもテレポートを許すが、そもそも50Fに降りない方を
しっかり作ること」.  n1-a life-531 on the Castle's 50F climb (deep_climb) fell through two trap
doors (50F -> 52F -> 54F, 2026-11-22 08:04) and lost the climb's landing; on 2026-11-19 19:59 it
had entered the Mountain's 50F, no stair the policy took (the depth gate refuses every one).

What the game does (C:/hengband/src):

- A trap door (grid/trap.cpp hit_trap, TrapType::TRAPDOOR) drops the player one floor or two
  (``TRAP_DOOR_DROPS``), unless levitating (「落とし戸を飛び越えた。」); on a quest floor it hurts
  and changes nothing.  The source reads one (FloorChangeMode::DOWN, floor-leaver.cpp
  jump_floors), but the viewing server's diaries (playrecord-SOAK.txt of every life, 2026-11-23)
  count 106 falls of one floor and 64 of two, among them the Castle's 48F -> 50F of n1-a
  life-535 (2026-11-23 00:59:50, 「48階(城): 落とし戸に落ちた」 then 「城の最深階50階に到達した」,
  one game turn apart, the 2d8 of one trap door taken) and the Mountain's 48F -> 50F three
  times; what sets the second floor is not found in the source.  None is placed on a dungeon's last floor, the arena or a quest
  (FloorType::select_random_trap).  A random trap is placed hidden (place_trap_at: ``mimic``):
  it is shown by a trap detection (detect_feat_flag, which also clears CAVE_UNSAFE in its range:
  the board's ``unsafe_rows``), by the passive search of a step (a chance, skill_srh) or by
  stepping on it.  A disarm that fails badly sets it off.
- Teleport Level (spell-kind/spells-world.cpp teleport_level) goes up or down at random, always
  down on the dungeon's first floor and always up on its last one or a quest floor.  A monster's
  TELE_LEVEL and a nexus hit cast it on the player unless the player resists nexus (or saves).
- There is no Deep Descent scroll in this game (object-use/read/scroll-read-executor.cpp).

A floor change is *sanctioned* (``sanctioned``) when it lands above 50F, or on the Castle's 50F
landing of the held climb (deep_climb, owner 2026-11-22 「城の50Fに帰還してすぐ38〜42Fへ登る」).
On a floor where a fall of one or two floors would land unsanctioned (``at_risk``: no
*Destruction* means, not levitating, a trap door possible here; 48F and 49F):

- the known trap cells are kept off by every walk (``refresh_avoid``, the shared avoid set) and
  no step enters one, a disarm included (``step_refused``);
- before a walk leaves the detected area (a walkable neighbour still CAVE_UNSAFE), the traps are
  detected (``key``: the absorbed Detect Traps, a carried Staff or Scroll of Detect Traps, a Rod of
  Trap Location or of Detection);
- without a detection means, a 48F or 49F floor is left (``key``: the up stairs underfoot, else
  Word of Recall, waited for in place) -- the fall would newly reach 50F; on the climb's floors
  (deep_climb.climb_floor: its 50F+ floors and its floors below the band) the climb goes on (the
  owner's exception put it there, and it walks to the up stairs) and a fall onto 50F+ stops the
  bot (deep_climb.stop_key);
- in town, no Word of Recall lands where ``key`` would leave at once (``landing_refused``, asked
  by policy._recall_destination_safe and policy._fallback_landing_allowed): n1-a life-535
  (Warrior Lv40, 2026-11-23 00:19-00:21) recalled to Angband's 49F and back five times
  (deep-fall-guard:recall), then the no-depth-progress lease sent it to the Castle's 48F landing,
  whose trap door dropped it onto 50F.  A refused landing goes to the unsafe-recall fallback,
  whose Castle climb (dive_floor.pick_refused, its band at most 45F, owner 2026-11-22
  「城は45Fまでにする。ギリギリを攻めない。」) climbs from it at once.  The detection the gate
  counts is the one ``key`` would cast there (``holds_detection``: a Magic-Eater's absorbed power
  only with a charge and a reliable cast, ``_absorbed_detection``), so the gate and the leave
  give one answer (n1-d life-010 2026-12-14: eight town reads onto Angband's 49F, each read
  back at once).  A landing refused only for the detection is what the town buys Scrolls of
  Detect Traps for (trap_detection_scrolls, supervisor 2026-12-14): carried, they admit it;
- no stair down is taken onto such a floor without a detection means (``descent_exposed``,
  read by deep_admission's ``stairs``: policy._deep_stair_refused, ``descent_refused``): the connected stairs put a descent on an up staircase
  (floor-changer.cpp set_stairs), so the leave and the descent would alternate.  The last
  escape down the stairs underfoot (``_down_stairs_underfoot_key``) is kept: the leave follows
  on the floor below;
- the leave by the up stairs is an escape by stairs (fled_floor_stairs ``note_flight``, owner
  2026-10-31 「逃げた階に戻らないための決定」, the one record of a floor left that the descent owners
  read): the stair it lands on leads back to the saved floor left, and is not taken again.
  ``descent_refused`` reads the means held, ``key`` the means usable on the board: the absorbed
  Detect Traps is not cast while a threat is in view or the character was just hit (me_powers
  ``_hostiles_allow``; beside harmless hostiles it is, owner 2026-11-22 「害の無い敵の横でも唱える」),
  nor after its failures at the place.  n1-c life-220 (Magic-Eater Lv32, Angband, 2026-11-22
  10:24): the 49F arrival stair stood in view of five sleeping ogres, which then held the absorbed
  Detect Traps back; the leave went up onto 48F's down stair and ``descend`` loaded the same
  49F, 20 times until the loop detector stopped the bot.  Another down stair of the floor above
  is a new floor.

Teleport Level is not read where its downward half lands unsanctioned (``teleport_level_refused``,
asked by every reader: the immobile summoner's exits, the item-destroying breeder's leave and the
threat escape's means), nor where it lands on a guardian floor no Word of Recall may land on
(``guardian_floor_below``): the arrival makes that floor the dungeon's recall landing.
"""
from __future__ import annotations

from hengbot import fled_floor_stairs, game_messages
from hengbot.model import (
    SV_ROD_DETECTION, SV_SCROLL_DETECT_TRAP, SV_STAFF_DETECT_TRAP, TVAL_ROD, TVAL_SCROLL,
    TVAL_STAFF,
)
from hengbot import deep_admission
from hengbot.policy_constants import (
    DESCEND_MIN_HP_RATIO, UP_STAIRS_KEY,
)

SV_ROD_DETECT_TRAP = 0   # sv-definition/sv-rod-types.h (トラップ感知のロッド)
# The carried devices ``key`` detects the traps with (finale_use asks it too).
TRAP_DEVICES = frozenset({(TVAL_ROD, SV_ROD_DETECT_TRAP), (TVAL_ROD, SV_ROD_DETECTION),
                          (TVAL_STAFF, SV_STAFF_DETECT_TRAP)})
REASON = "deep-fall-guard"
DETECT_REASON = f"{REASON}:detect-traps"
ASCEND_REASON = f"{REASON}:ascend"
RECALL_REASON = f"{REASON}:recall"
WAIT_RECALL_REASON = f"{REASON}:wait-recall"
STEP_REFUSED_REASON = f"{REASON}:trap-step-refused"
MEMORY = "_deep_fall_guard"
FAILURES_PER_PLACE = 3
# The floors a trap door drops (the module docstring: one, or two as the diaries show).
TRAP_DOOR_DROPS = (1, 2)
FAILED = frozenset({
    "杖をうまく使えなかった。", "You failed to use the staff properly.",
    "うまくロッドを使えなかった。", "You failed to use the rod properly.",
    "呪文をうまく唱えられなかった！", "You failed to get the magic off!",
    # A realm cast (cmd-action/cmd-spell.cpp:1078 with spell_category_name 「呪文」/"spell"): the
    # Chaos Warrior's Word of Destruction (realm_spells, 2026-12-14).
    "You failed to get the spell off!",
})


def sanctioned(policy, dungeon_id: int, depth: int, means=False) -> bool:
    """A floor change landing on ``depth`` of ``dungeon_id`` is admitted: above 50F, with the
    *Destruction* means (``means``, the caller's reading), or the held climb's 50F landing
    (deep_climb).  The readers here ask the means apart (``_exposed``, ``_exposed_landing``) and
    leave ``means`` False: the fall of a character without it."""
    return deep_admission.verdict(dungeon_id, depth, "trapdoor", means,
                                  climbing=lambda: climbing(policy, dungeon_id)).admitted


def climbing(policy, dungeon_id: int) -> bool:
    """The held climb is on ``dungeon_id`` (deep_climb)."""
    from hengbot import dive_floor

    return dive_floor.climb_dungeon(policy) == dungeon_id


def fall_unsanctioned(policy, dungeon_id: int, depth: int) -> bool:
    """A trap door or a Teleport Level down from ``depth`` of ``dungeon_id`` may land
    unsanctioned (``TRAP_DOOR_DROPS``), no deeper than the dungeon's last floor (the diaries'
    three falls from the Mountain's 49F all landed on its last floor, 50F)."""
    info = policy._dungeon_knowledge.get(dungeon_id)
    last = info.max_depth if info is not None and info.max_depth > 0 else None
    return any(not sanctioned(policy, dungeon_id,
                              depth + drop if last is None else min(depth + drop, last))
               for drop in TRAP_DOOR_DROPS)


def _exposed(policy, snapshot) -> bool:
    """A dungeon floor of no quest, without the *Destruction* means (the board's own)."""
    from hengbot import destruction_use

    floor_key = getattr(snapshot, "floor_key", None)
    if (getattr(snapshot, "in_town", False) or not floor_key or floor_key[1] <= 0
            or floor_key[2] != 0 or getattr(snapshot, "inside_arena", False)
            or policy._on_random_quest_floor(snapshot)):
        return False
    return not destruction_use.holds_means(policy, snapshot)


def _last_floor(policy, snapshot) -> bool:
    """The dungeon's last floor: no stair down, so no trap door either (explored_floor
    ``no_way_down``)."""
    from hengbot import explored_floor  # import cycle

    return explored_floor.no_way_down(policy, snapshot.floor_key[0], snapshot.dungeon_level)


def at_risk(policy, snapshot) -> bool:
    """A trap door here would land unsanctioned."""
    from hengbot import ability_sources

    return (_exposed(policy, snapshot) and not _last_floor(policy, snapshot)
            and not ability_sources.has_ability(snapshot.player, "levitation")
            and fall_unsanctioned(policy, snapshot.floor_key[0], snapshot.dungeon_level))


def is_detect_traps_scroll(item) -> bool:
    """A Scroll of Detect Traps the gate counts and ``_detection_key`` reads (known, aware, held):
    the one definition the purchase (trap_detection_scrolls) counts too.  The read's own
    refusals (blind, confused, an unlit grid: policy._can_read_scrolls) are the board's state,
    asked by ``_detection_key`` where it reads."""
    return (item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_DETECT_TRAP and item.known
            and item.aware and item.count > 0)


def holds_detection(policy, snapshot, *, scrolls: bool = True) -> bool:
    """A trap detection ``key`` could use: a carried Rod of Trap Location / Detection, a charged
    Staff or a Scroll of Detect Traps (``is_detect_traps_scroll``; left out with ``scrolls``
    False, the question trap_detection_scrolls asks), or a Magic-Eater's absorbed power ``key``
    casts (``_absorbed_detection``)."""
    from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER

    for item in snapshot.inventory:
        if is_detect_traps_scroll(item):
            if scrolls:
                return True
            continue
        if not item.known or not item.aware or item.count <= 0:
            continue
        if item.tval == TVAL_ROD and item.sval in (SV_ROD_DETECT_TRAP, SV_ROD_DETECTION):
            return True
        if item.tval == TVAL_STAFF and item.sval == SV_STAFF_DETECT_TRAP and item.charges > 0:
            return True
    if getattr(snapshot.player, "class_id", None) != PLAYER_CLASS_MAGIC_EATER:
        return False
    return _absorbed_detection(policy, snapshot)


def _absorbed_detection(policy, snapshot) -> bool:
    """An absorbed power ``key`` casts for the traps (``_detection_key``: me_powers' rows of a
    ``TRAP_CELL`` trigger, the Detect Traps staff) with a charge and a cast the game carries out on
    this board (me_powers.settles: at me_capability.RELIABLE_MIN_SUCCESS or better under the
    board's INT, level and stun, the row's own gate).  A power ``key`` never casts, or casts only
    below the line, is no detection: the town would recall onto a 48F/49F floor whose ``key``
    reads Word of Recall at once, the departure reading it again on the town's next visit
    (n1-d life-010, Zombie Magic-Eater Lv34 of INT 8, 2026-12-14 07:25-07:26: eight round trips
    town -> Angband 49F -> town, 36 absorbed Detect Traps charges held, until the departure's
    Recall stock fell below its floor, ``town:blocked:survival:recall_departure_ready``)."""
    from hengbot import me_capability, me_powers

    return any(
        any(me_powers.TRAP_CELL in me_powers.TRIGGERS[name].occasions for name in power.triggers)
        and me_capability.charges(policy, snapshot, *power.ident) > 0
        and me_powers.settles(policy, snapshot, power)
        for power in me_powers.POWERS)


def descent_refused(policy, snapshot, destination: int) -> bool:
    """A stair down onto ``destination`` is refused (deep_admission's ``stairs``, one answer with
    policy._deep_stair_refused, owner 2026-11-23 (b)-2 「入らない」): 50F+ without the means, or a
    floor where a trap door lands unsanctioned without a trap detection (``descent_exposed``)."""
    return policy._deep_stair_refused(snapshot, destination)


def descent_exposed(policy, snapshot, destination: int) -> bool:
    """A stair down onto ``destination`` would put the character where a trap door lands
    unsanctioned, without a trap detection: the descent is not taken.  Without it the 49F
    floor's leave (``key``: the up stairs underfoot, where the connected stairs put a descent)
    and the descent into it would alternate.  A random quest's floor has no trap door, nor the
    dungeon's last floor (FloorType::select_random_trap)."""
    if (snapshot.in_town or snapshot.dungeon_level <= 0 or not snapshot.floor_key
            or snapshot.floor_key[2] != 0):
        return False
    return _exposed_landing(policy, snapshot, snapshot.floor_key[0], destination)


def _exposed_landing(policy, snapshot, dungeon: int, depth: int, *,
                     scrolls: bool = True) -> bool:
    """``depth`` of ``dungeon`` is a floor whose fall may land unsanctioned, and the character
    holds neither the *Destruction* means, nor levitation, nor a trap detection (the Scrolls of
    Detect Traps left out with ``scrolls`` False: ``holds_detection``)."""
    from hengbot import ability_sources, destruction_use, random_quest_hold

    if depth <= 0 or not fall_unsanctioned(policy, dungeon, depth):
        return False
    from hengbot import explored_floor  # import cycle
    if explored_floor.no_way_down(policy, dungeon, depth):
        return False
    if depth in random_quest_hold._pending_random_levels(policy, snapshot, dungeon):
        return False
    if destruction_use.holds_means(policy, snapshot):
        return False
    if ability_sources.has_ability(snapshot.player, "levitation"):
        return False
    return not holds_detection(policy, snapshot, scrolls=scrolls)


def landing_refused(policy, snapshot, dungeon_id: int, depth: int, *,
                    scrolls: bool = True) -> bool:
    """A Word of Recall landing on ``depth`` of ``dungeon_id`` that ``key`` would leave at once
    (the module docstring, n1-a life-535): the town's destination gates refuse it.  The held
    climb's dungeon is not refused: its floors below the band are climbed at once (deep_climb).
    ``scrolls`` False leaves the carried Scrolls of Detect Traps out: the landing the town buys
    them for (trap_detection_scrolls, supervisor 2026-12-14)."""
    from hengbot import dive_floor

    if dive_floor.climb_dungeon(policy) == dungeon_id:
        return False
    return _exposed_landing(policy, snapshot, dungeon_id, depth, scrolls=scrolls)


def teleport_level_refused(policy, snapshot) -> bool:
    """A Teleport Level read here could go down onto an unsanctioned floor, onto a floor the depth
    gates refuse (``gated_floor_below``), or onto a guardian floor no Word of Recall may land on
    (``guardian_floor_below``).  The one answer every reader of the means asks: the immobile
    summoner's exits, the item-destroying breeder's leave, the threat escape's means and the
    escape scroll's finder (policy ``_find_teleport_scroll``)."""
    return ((_exposed(policy, snapshot) and not _last_floor(policy, snapshot)
             and fall_unsanctioned(policy, snapshot.floor_key[0], snapshot.dungeon_level))
            or guardian_floor_below(policy, snapshot) or gated_floor_below(policy, snapshot))


def sink_depths(policy, snapshot) -> tuple[int, ...]:
    """The floors a Teleport Level read here can go down to, none where it always goes up (a quest
    floor or the dungeon's last floor, spell-kind/spells-world.cpp:133) or off a dungeon floor.
    The game moves one floor down (floor/floor-leaver.cpp:324-346; two from a shaft underfoot,
    :310-333); the floor two below is counted too, the dungeon's last floor bounding it: n1-e
    life-022 (2026-12-21 02:16:51 and 02:20:55) went 79F -> 81F and 63F -> 65F standing on plain
    floor (terrain 1), a step the source read here does not explain."""
    floor_key = getattr(snapshot, "floor_key", None)
    if (getattr(snapshot, "in_town", False) or not floor_key or floor_key[1] <= 0
            or floor_key[2] != 0 or getattr(snapshot, "inside_arena", False)
            or policy._on_random_quest_floor(snapshot) or _last_floor(policy, snapshot)):
        return ()
    from hengbot import explored_floor  # import cycle
    below = snapshot.dungeon_level + 1
    if explored_floor.no_way_down(policy, floor_key[0], below):
        return (below,)
    return (below, below + 1)


def gated_floor_below(policy, snapshot) -> bool:
    """A floor a Teleport Level can go down to (``sink_depths``) is one no stair down is taken to:
    50F+ without the *Destruction* means or an exposed fall (policy ``_deep_stair_refused``, owner
    2026-11-14 / 2026-12-11), or past the dungeon's depth cap (angband_cap ``capped_at``: the
    speed, max HP 800 of 80F and level rows, owner 2026-12-20).  n1-e life-022 read it at Angband
    79F under the 800 gate and at the Castle 63F without the means (2026-12-21)."""
    from hengbot import angband_cap  # import cycle

    dungeon = snapshot.floor_key[0] if getattr(snapshot, "floor_key", None) else 0
    return any(policy._deep_stair_refused(snapshot, depth)
               or angband_cap.capped_at(dungeon, depth, policy)
               for depth in sink_depths(policy, snapshot))


def guardian_floor_below(policy, snapshot) -> bool:
    """A floor a Teleport Level can go down to from here (``sink_depths``) is a guardian floor no
    Word of Recall lands on (policy ``_recall_landing_guardian_blocked``: a guardian the kit
    cannot pass, or a T1 guardian, owner 2026-11-10).  The arrival saves the dungeon's recall
    depth there (max_dlv), so every later pick refuses the dungeon: n1-a life-550's own
    summoner:teleport-level put the Castle's recall depth on its 65F (2026-12-18) and the Dark
    cave's on its 72F (2026-12-20 09:52), and the town end's dive then sent the Lv48 character to
    the Orc cave 23F, the deepest landing left."""
    return any(policy._recall_landing_guardian_blocked(snapshot, snapshot.floor_key[0], depth)
               for depth in sink_depths(policy, snapshot))


def _trap_cells(snapshot) -> set:
    return {position for position, grid in snapshot.grids.items() if grid.trap}


def refresh_avoid(policy, snapshot) -> None:
    """Every decision: on an at-risk floor every known trap cell joins the shared avoid set."""
    if not at_risk(policy, snapshot):
        return
    cells = _trap_cells(snapshot) - {snapshot.player.position}
    if cells - policy._engagement_avoid_cells:
        policy._engagement_avoid_cells |= cells


def step_refused(policy, snapshot, grid) -> bool:
    """No step onto a known trap, a disarm included, on an at-risk floor."""
    if grid is None or not grid.trap or not at_risk(policy, snapshot):
        return False
    policy.last_reason = STEP_REFUSED_REASON
    return True


def _unsafe(snapshot, position) -> bool:
    rows = snapshot.unsafe_rows
    if rows is None or snapshot.unsafe_rows_malformed:
        return True
    if not (0 <= position.y < len(rows)) or not (0 <= position.x < len(rows[position.y])):
        return True
    return bool(rows[position.y][position.x])


def _undetected_neighbour(policy, snapshot) -> bool:
    return any(_unsafe(snapshot, cell)
               for cell in policy._walkable_neighbors(snapshot, snapshot.player.position))


def _memory(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        memory = {"floor": snapshot.floor_key, "pending": None, "failed": {}, "done": set()}
        setattr(policy, MEMORY, memory)
    return memory


def observe(policy, snapshot) -> None:
    """Every decision: settle the last detection (a failed use counts at its place)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key or memory["pending"] is None:
        return
    turn, position = memory["pending"]
    if snapshot.turn == turn:
        return
    memory["pending"] = None
    if game_messages.shows(snapshot.messages, FAILED):
        memory["failed"][position] = memory["failed"].get(position, 0) + 1
    else:
        memory["done"].add(position)


def _detection_key(policy, snapshot) -> str | None:
    from hengbot import me_powers
    from hengbot.item_reservation import reserved_item_command

    key = me_powers.power_key(policy, snapshot, me_powers.TRAP_CELL)
    if key is not None:
        return key
    player = snapshot.player
    if player.blind or player.confused or player.hallucinated:
        return None
    for tval, svals, verb in ((TVAL_ROD, (SV_ROD_DETECT_TRAP, SV_ROD_DETECTION), "rod"),
                              (TVAL_STAFF, (SV_STAFF_DETECT_TRAP,), "staff"),
                              (TVAL_SCROLL, (SV_SCROLL_DETECT_TRAP,), "read")):
        for item in snapshot.inventory:
            if item.tval != tval or item.sval not in svals or not item.known or not item.aware:
                continue
            if tval == TVAL_STAFF and item.charges <= 0:
                continue
            if tval == TVAL_ROD and item.charging:
                continue
            if tval == TVAL_SCROLL and (not is_detect_traps_scroll(item)
                                        or not policy._can_read_scrolls(snapshot)):
                continue
            key = reserved_item_command(policy, snapshot, verb, item)
            if key is not None:
                return key
    return None


def key(policy, snapshot):
    """On an at-risk floor, before a walk leaves the detected area: detect the traps, else (on a
    floor whose fall would newly reach 50F) leave it."""
    from hengbot import deep_climb, deep_teleport

    if not at_risk(policy, snapshot) or not _undetected_neighbour(policy, snapshot):
        return None
    from hengbot import me_powers
    from hengbot.model import game_distance

    memory = _memory(policy, snapshot)
    here = snapshot.player.position
    if here in memory["done"] or (
            (snapshot.unsafe_rows is None or snapshot.unsafe_rows_malformed)
            and any(game_distance(here, place) <= me_powers.DETECT_RAD - 2
                    for place in memory["done"])):
        # Detected from here (or, without the board's flags, from near enough).
        return None
    if memory["failed"].get(here, 0) < FAILURES_PER_PLACE:
        detect = _detection_key(policy, snapshot)
        if detect is not None:
            memory["pending"] = (snapshot.turn, here)
            policy.last_reason = DETECT_REASON
            return detect
    from hengbot import destruction_use

    if destruction_use.means_unread(policy, snapshot):
        # A restarted Magic-Eater's absorbed *Destruction* not read yet is not "no means"
        # (destruction_use.means_unread): the read comes first, then the leave if still none.
        return None
    if deep_climb.climb_floor(policy, snapshot):
        # The owner's exception put the climb here (its 50F+ floors and its floors below the
        # band): it goes on to the up stairs (deep_climb.key); a fall onto 50F+ stops the bot
        # (deep_climb.stop_key).  The climb's 49F, its fall of two floors onto 51F, is no leave.
        return None
    grid = snapshot.grid_at(here)
    if grid is not None and policy._is_upstairs_target(snapshot, grid) \
            and snapshot.player.hp_ratio >= DESCEND_MIN_HP_RATIO:
        # The connected stairs land this leave on the down stair of the saved floor above whose
        # ``special`` is this very floor (fled_floor_stairs): that stair is not a descent target
        # again, so a detection held but not usable here (``_detection_key``: a threat in view,
        # the failures, blindness) does not alternate with the descent (n1-c life-220).
        fled_floor_stairs.note_flight(policy, snapshot)
        policy.last_reason = ASCEND_REASON
        return UP_STAIRS_KEY
    if snapshot.player.recalling:
        # The Recall counts down (15-35 turns): no walk across the undetected floor meanwhile.
        policy.last_reason = WAIT_RECALL_REASON
        from hengbot import recall_wait_rest  # leaf
        return recall_wait_rest.key(policy, snapshot)
    return deep_teleport._recall_key(policy, snapshot, RECALL_REASON)
