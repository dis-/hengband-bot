"""Status treatment: Cure Critical Wounds (or Healing) for blindness, confusion, cuts.

A Magic-Eater casts its absorbed Cure Light Wounds for blindness before the
cheap cure potion (owner 2026-11-07, ``absorbed_cure_key``); a cast counts as
a cure for the re-blind latch below.

Cure Critical Wounds is status treatment, never an HP-response potion
(_find_status_cure_potion keeps it ahead of Healing).  Blindness also hides
every monster and forbids reading, so the unseen-attacker branch cures it
before walking (death 1, #47, n1-a life-446: blinded beside a dragon, it
stepped into the adjacent monster five times and drank the cure at HP 15).

Blinded again right after a cure (owner 2026-11-01, #47 D57, memory
d57-survival-answers-decision-20261101): 「基本的には今のまま。回復後即盲目に
なった場合は戦闘による状況打開を試みる。致命傷治癒はHP回復の効果に期待しない。
HPが減ったら体力回復かテレポート。」  n1-c life-084 (迷宮14階): a 充血アイ
(NEVER_MOVE, GAZE:BLIND) re-blinded it on the board right after each Cure
Critical Wounds -- the board showed the cure's 「やっと目が見えるようになった。」
(status/bad-status-setter.cpp:68) and the player blind again -- until all
nine were spent.  Such a board latches the blindness until the player sees
again or leaves the floor: while blind_strike remembers an attacker beside
the player no cure is drunk for it and ``fight_through_key`` strikes that
cell instead; below the low-HP threshold the survival ladders keep the turn
(Healing, a teleport, their own blind strike).  With no remembered attacker
the unseen attacker's melee blow on the board is struck back the way every
survival path answers it (unseen_strike, owner 2026-10-03 「近接で敵の方向が
分からなければランダムな方向に攻撃。」); with neither there is nothing to
fight and the cure stays as before.  n1-b life-299 (2026-11-03 01:26,
オークの洞窟19階): a ヴラスタ (BITE:BLIND x2) came out of the dark and
blinded it before any sighted board showed it, so nothing was remembered;
seven Cure Critical Wounds went on the blindness, each re-blinded by the
next bite.  Confusion and cuts are still treated.

The latch holds while the blow that re-blinded the player keeps landing.
n1-b life-306 (2026-11-04 01:54, 鉄獄19階): the ヴラスタ that re-blinded it died
on the third blind board; no bite landed again, yet the latch kept nine Cure
Critical Wounds and fifteen Teleport scrolls shut for 35 blind strikes, most at
empty air, from HP 378 to death under 赤オクタロック's crush and shots.  On a board
without that blow the cure is drunk as before; a new re-blinding latches again.

A heavy loss while blind (owner 2026-11-04): 「スピードの薬を先に飲む。加えて、
体力が減っているand盲目の状態では致命傷の治癒より体力回復の薬を優先して使用
する。」  n1-a life-474 (2026-11-03 21:39, 鉄獄49階): 何か's darkness storm
took HP 774 -> 505 and blinded it; it drank Cure Critical Wounds with three
Potions of Speed carried and the next two spells killed it.  An unseen caster's
heavy hit takes the Speed dose first (``speed_first_key``; a hasted player goes
straight to the cure), and a heavy total loss cures with the potion that also
restores HP (``cure_potion``).  Cure Critical Wounds is still no HP recovery:
this only reorders the blindness cures.  Below the low-HP threshold a carried
HP recovery potion goes before the Speed dose (owner 2026-11-04 「低い時は体力
回復が先」).

Confused again right after a cure, on the 即死 board (owner 2026-11-09, question D
of n1-b life-350: 「加速できていなければ加速を先に使う。HPが減っている時は体力回復を
優先。」).  迷宮15階: the アンバーハルク's gaze (GAZE:CONFUSE) confused the player
again on the board after each Cure Critical Wounds -- the board showed the cure's
「やっと混乱がおさまった。」 (status/bad-status-setter.cpp:147) and the player
confused -- and HP 196 went 168, 77, 23, dead, with two Potions of Healing
carried.  Confused, no scroll is read (cmd-read.cpp:37 cmd_limit_confused) and no
absorbed power cast (cmd-magiceat.cpp:463); a potion is quaffed (cmd-quaff.cpp and
ObjectQuaffEntity have no confusion refusal), so the Speed dose is the potion
(speed_dose.key: the absorbed Speed is refused while confused,
me_staff_sequence.cast_blocked).  Such a board latches the confusion
(``confusion_relapsed``) until the player is clear or leaves the floor.  There the
emergency ladder's cure (``instant_death``, threat tiers 3.1) takes the Speed dose
first when not hasted, and cures with the HP recovery potion when HP is down -- the
11-04 line of 「体力が減っている」 (a loss of at least 1/3 of max HP,
``_heavy_loss``); below the low-HP threshold with such a potion carried it goes
before the Speed dose, as for blindness (owner 2026-11-04 「低い時は体力回復が先」).
"""

from math import ceil

from hengbot import ability_sources, game_messages
from hengbot import blind_strike, combat_answer, healing_reserve, me_absorbed_substitutes, me_capability, me_power_success, speed_dose, unseen_strike
from hengbot.game_messages import KILL_LINE_DESTROYED, KILL_LINE_KILLED, KILL_LINE_SLAIN
from hengbot.item_reservation import reserved_item_command
from hengbot.magic_eater_devices import power_command_refused
from hengbot.model import (
    SV_POTION_CURE_CRITICAL, SV_POTION_CURING, SV_POTION_HEALING, SV_POTION_LIFE, SV_POTION_STAR_HEALING,
    SV_ROD_HEALING, SV_STAFF_HEALING, TVAL_FOOD,
)
from hengbot.monrace_knowledge import STUN_ABILITIES, STUN_BLOW_EFFECTS
from hengbot.policy_constants import HEAL_ORDER, REST_MACRO, REST_TARGET_HP_RATIO, WAIT_KEY


SIGHT_RESTORED = frozenset({"やっと目が見えるようになった。", "You can see again."})
# status/bad-status-setter.cpp:147 (set_confusion, the confusion ending).
CONFUSION_ENDED = frozenset({"やっと混乱がおさまった。", "You feel less confused now."})
_CONFUSION_PENDING = "_confusion_cure_turn"     # (floor, turn) of the last confusion cure
_CONFUSION_LATCH = "_confusion_relapse_floor"    # floor whose confusion came back after a cure
RELAPSE_SPEED_REASON = "emergency:reconfused-speed"
# (floor, count) of the cures undone beside a faster confuser on that floor (confusion_cure_futile).
_CONFUSION_RELAPSES = "_confusion_relapse_count"
# Supervisor 2026-12-07 (the request's 「2 such re-confusions」): the second undone cure shows the
# confuser outpaces every cure; the first may be a single unlucky claw.
CONFUSION_RELAPSE_FIGHT_COUNT = 2
CONFUSION_FIGHT_REASON = "confused:fight-through"
BLINDED = "目が見えなくなってしまった！"   # status/bad-status-setter.cpp set_blindness
_PENDING = "_blind_cure_turn"         # (floor, turn) of the last blindness cure
_LATCH = "_blind_cure_futile_floor"   # floor whose current blindness is not cured
_LATCH_BLOW = "_blind_cure_futile_blow"  # the blow text that re-blinded it, if named
_ATTACKER = "_blind_attacker_floor"   # floor whose unseen attacker no kill has followed
# monster-damage.cpp show_kill_message (also after 「せっかくだから」); get_died_message's
# 「…は死んだ。」 is not among them.
_KILL_ENDINGS = (KILL_LINE_KILLED, KILL_LINE_DESTROYED, KILL_LINE_SLAIN)
# MonsterAttackPlayer::process_thief_teleport (monster-attack-player.cpp:526-527): the thief
# that touched and stole is teleported away (teleport_away, MAX_PLAYER_SIGHT * 2 + 5).  The
# 「...ようとしたがバリアに防がれた。」 variant keeps it beside the player, so it is not here.
THIEF_FLED = frozenset({"泥棒は笑って逃げた！", "The thief flees laughing!"})
FIGHT_THROUGH_REASON = "blind:fight-through"
# Owner 2026-11-10 (G1 of n1-a life-504) 「飲まずに戦うか待つ」: the short blindness of a light
# or darkness attack.  effect_player_lite / effect_player_dark
# (effect-player-resist-hurt.cpp:412 and 453) set randint1(5) + 2 = 3-7 ticks, and only on a
# player who is not blind already; the timer drops one a tick (magic-effects-timeout-reducer.cpp,
# TURNS_PER_TICK = 10 game turns, gamevalue.h), so it ends within 70 game turns.  The attacks
# that carry it name their element (mspell-breath.cpp:111-112 「閃光」「暗黒」 in 「{}が{}のブレスを
# 吐いた。」, mspell-ball.cpp:100-105 the darkness storm and the starburst).
SHORT_BLIND_SOURCES = ("閃光のブレスを吐いた。", "暗黒のブレスを吐いた。", "暗黒の嵐の呪文を念じた。",
                       "スターバーストの呪文を念じた。", "breathes light.", "breathes darkness.",
                       "invokes a darkness storm.", "invokes a starburst.")
SHORT_BLIND_MAX_GAME_TURNS = 7 * 10
# A blindness of another source on the same board: the gas trap's
# (trap.cpp TrapType::BLIND, 25-74 ticks) adds to the running timer without the 「目が見えなく
# なってしまった！」 of a fresh one (mod_blindness).
_LONG_BLIND_TEXTS = ("黒いガスに包み込まれた！", "A black gas surrounds you!")
_SHORT_BLIND = "_short_blind_onset"   # (floor, turn) of a light/darkness blindness
SHORT_BLIND_MELEE_REASON = "blind:short-melee"
SHORT_BLIND_STRIKE_REASON = "blind:short-strike"
SHORT_BLIND_WAIT_REASON = "blind:short-wait"
# The absorbed Cure Light Wounds cast (absorbed_cure_key adds the cast suffix).
ABSORBED_CURE_REASON = "item:cure-light"
EMERGENCY_ABSORBED_CURE_REASON = "emergency:cure-light"
# Food states in which a long rest does not starve the player (the rest gate
# of the survival ladder uses the same three).
_REST_FOOD_STATES = frozenset({"normal", "full", "gorged"})
# A loss of at least 1/3 of max HP is heavy (the one line of owner 2026-11-04).
_HEAVY_LOSS_DIVISOR = 3
# Cheapest first.  Every one clears blindness: Healing and *Healing* are
# cure_critical_wounds(300 / 1200), Life is life_stream (quaff-effects.cpp:128-133,
# spells-status.cpp:289 and 397).  policy_constants.HEAL_ORDER.
_HP_RECOVERY_CURES = HEAL_ORDER
# The mushrooms that cure blindness or confusion, by sval, with what each cures
# (sv-food-types.h; cmd-eat.cpp exe_eat_food_type_object: CURE_BLINDNESS set_blindness(0),
# CURE_CONFUSION set_confusion(0), CURE_SERIOUS cure_serious_wounds, which clears both,
# spells-status.cpp:362-376).  The effect comes before any race's food handling, and
# do_cmd_eat_food has no blindness or confusion refusal (unlike reading, cmd-read.cpp).
CURE_MUSHROOMS = {
    16: frozenset({"blind", "confused"}),  # SV_FOOD_CURE_SERIOUS
    13: frozenset({"blind"}),               # SV_FOOD_CURE_BLINDNESS
    15: frozenset({"confused"}),            # SV_FOOD_CURE_CONFUSION
}
CURE_MUSHROOM_REASON = "item:cure-mushroom"
EMERGENCY_CURE_MUSHROOM_REASON = "emergency:cure-mushroom"

# --- poison (2026-11-26) ----------------------------------------------------------------------
# Supervisor 2026-11-26 on the non-Zombie characters (owner 「ゾンビでない種族を扱うならば、毒耐性と
# 地獄耐性の評価をちゃんとした方が良い」): every character before was a Zombie, which resists poison
# (race-info-table.cpp) and is never poisoned (an unresisted poison effect or a POISON blow alone
# sets the timer), so nothing here treated it.  The game:
# - hp-mp-processor.cpp process_player_hp_mp: each game tick (10 game turns) a poisoned player
#   takes 1 HP (take_hit 「毒」, no message) and regenerates nothing (regen_amount 0);
# - magic-effects-timeout-reducer.cpp: the timer drops adj_con_fix[CON] + 1 a tick (at least 1);
# - player-damage.cpp take_hit disturbs, which ends a rest (disturbance.cpp), so a rest while
#   poisoned lasts one tick and heals nothing: the rest gates keep refusing it and the player
#   acts on (explores, fights) while the poison runs out;
# - the cures: Cure Critical Wounds, Healing, *Healing* (cure_critical_wounds set_poison(0),
#   spells-status.cpp), the Potion of Cure Poison (quaff-effects.cpp, dungeon only) and the
#   Mushroom of Cure Poison (cmd-eat.cpp); Cure Light and Cure Serious Wounds do not cure it.
#   The Temple always stocks Cure Critical Wounds (articles-on-sale.cpp), which the supply ledger
#   already carries from 1F ("cure", policy.SUPPLY_THRESHOLDS);
# - the timer a hit sets: a POISON blow randint1(rlev) + 5 (monster-attack-switcher.cpp), an
#   unresisted poison bolt, ball or breath 10 + randint1(dam) (effect-player-switcher.cpp).
# The board shows only that the player is poisoned, so the timer is estimated as 10 + the HP the
# poisoning board took (the bolt's bound; a blow's is lower) and run down one per tick (the CON
# reduction left out: an overestimate).  The cure is drunk when that estimate is more than
# ``POISON_CURE_SHARE`` of max HP, or when HP is below ``POISON_CURE_HP_RATIO``; else the poison is
# left to run out.
POISON_CURE_SHARE = 0.15
POISON_CURE_HP_RATIO = 0.5
# The most a board's poison ticks take without an attack (one player action is a tick at normal
# speed, two at -10): a larger loss is a hit.
POISON_TICK_LOSS_MAX = 5
POISON_ONSET = frozenset({"毒に侵されてしまった！", "You are poisoned!"})  # bad-status-setter.cpp
_POISON_ESTIMATE = "_poison_estimate"  # (estimated timer, game turn of the estimate)
SV_POTION_CURE_POISON = 27   # sv-potion-types.h
SV_FOOD_CURE_POISON = 12     # sv-food-types.h
POISON_CURE_REASON = "item:cure-poison"
GAME_TURNS_PER_TICK = 10


def _observe_attacker(policy, snapshot) -> None:
    """Remember, per floor, an unseen attacker that hit the blind player and
    that no kill has followed (the board's messages in their order)."""
    player = snapshot.player
    if not player.blind or getattr(policy, _ATTACKER, None) not in (None, snapshot.floor_key):
        setattr(policy, _ATTACKER, None)
    if not player.blind:
        return
    for message in snapshot.messages:
        text = unseen_strike.message_text(message)
        if text.endswith(unseen_strike.JA_BLOW_ACTS) or (
                getattr(policy, "_took_damage", False) and policy._is_unseen_attack_message(text)):
            setattr(policy, _ATTACKER, snapshot.floor_key)
        elif text.endswith(_KILL_ENDINGS) or text in THIEF_FLED:
            # n1-a life-504 (2026-11-10, 鉄獄24階): 「何かに触られた。」 then 「泥棒は笑って
            # 逃げた！」 left the floor's attacker latched for good, though the thief
            # was teleported away; nothing hit the blind player after it.
            setattr(policy, _ATTACKER, None)


def attacker_gone(policy, snapshot) -> bool:
    """No unseen attacker is left on this floor as far as the blind player
    knows: none hit it since it went blind, or a kill (or a thief's escape,
    ``THIEF_FLED``) followed the last blow."""
    return getattr(policy, _ATTACKER, None) != snapshot.floor_key


def _observe_confusion(policy, snapshot) -> None:
    """Latch the confusion when the board after a cure shows it ended and back again; count
    such a relapse beside a faster confuser (``confusion_cure_futile``)."""
    player = snapshot.player
    if not player.confused or getattr(policy, _CONFUSION_LATCH, None) != snapshot.floor_key:
        setattr(policy, _CONFUSION_LATCH, None)
    relapses = getattr(policy, _CONFUSION_RELAPSES, None)
    if relapses is not None and relapses[0] != snapshot.floor_key:
        setattr(policy, _CONFUSION_RELAPSES, None)
    pending = getattr(policy, _CONFUSION_PENDING, None)
    if pending is None or snapshot.turn <= pending[1]:
        return
    setattr(policy, _CONFUSION_PENDING, None)
    if (pending[0] == snapshot.floor_key and player.confused
            and game_messages.shows(snapshot.messages, CONFUSION_ENDED)):
        setattr(policy, _CONFUSION_LATCH, snapshot.floor_key)
        if outpacing_confusers(policy, snapshot):
            count = getattr(policy, _CONFUSION_RELAPSES, None)
            setattr(policy, _CONFUSION_RELAPSES,
                    (snapshot.floor_key, (count[1] if count is not None else 0) + 1))


def outpacing_confusers(policy, snapshot) -> list:
    """The awake hostiles beside the player that confuse faster than it acts
    (confuser_contact ``outpacing_confuser``, the one race test): such a monster acts again between
    a cure and the player's next action, so the cure is undone before it buys anything."""
    from hengbot import confuser_contact, teleport_follower  # import cycle

    return [monster for monster in teleport_follower.adjacent(snapshot)
            if not monster.asleep and confuser_contact.outpacing_confuser(policy, snapshot, monster)]


def confusion_cure_futile(policy, snapshot) -> bool:
    """Confused, and on this floor a cure was undone ``CONFUSION_RELAPSE_FIGHT_COUNT`` times by a
    faster confuser beside the player, one of which is still there.

    Supervisor 2026-12-07 (refining owner 2026-11-14 「混乱した後は今のまま（治療の薬→尽きたら戦う）」
    as the blindness rule does, owner 2026-11-01 「回復後即盲目になった場合は戦闘による状況打開を試み
    る」): n1-d life-003 (オークの洞窟19階, 667833-667948) drank ten Cure Critical Wounds and two
    Healing into the <スラーネッシュ>の女悪魔 (speed +10 against +0), each undone by her next claws."""
    relapses = getattr(policy, _CONFUSION_RELAPSES, None)
    return bool(snapshot.player.confused and not snapshot.player.blind
                and relapses is not None and relapses[0] == snapshot.floor_key
                and relapses[1] >= CONFUSION_RELAPSE_FIGHT_COUNT
                and outpacing_confusers(policy, snapshot))


def confusion_fight_key(policy, snapshot, *, instant_death: bool = False) -> str | None:
    """While ``confusion_cure_futile``: strike the faster confuser beside the player instead of the
    confusion cure (the fight the 11-14 rule answers once the cures are spent), else None.  None
    where the HP recovery potion is the cure (``_hp_recovery_first``: the 即死 board's heavy loss,
    owner 2026-11-09 D): that heal stays, as the Speed dose and the low-HP heal before it."""
    if (not confusion_cure_futile(policy, snapshot)
            or _hp_recovery_first(policy, snapshot, instant_death=instant_death)):
        return None
    answer = combat_answer.adjacent_attack(
        policy, snapshot, outpacing_confusers(policy, snapshot), CONFUSION_FIGHT_REASON)
    return None if answer is None else answer.key


def confusion_relapsed(policy, snapshot) -> bool:
    """Confused again on the board right after a confusion cure, on this floor."""
    return snapshot.player.confused and getattr(policy, _CONFUSION_LATCH, None) == snapshot.floor_key


def _short_blind_source(messages) -> bool:
    """The board's fresh blindness came from a light or darkness attack: the last
    attack text before 「目が見えなくなってしまった！」 names that element, and no blow
    or gas trap stands between them."""
    texts = [unseen_strike.message_text(message) for message in messages]
    if BLINDED not in texts:
        return False
    for text in reversed(texts[:texts.index(BLINDED)]):
        if text.endswith(SHORT_BLIND_SOURCES):
            return True
        if (text.endswith(unseen_strike.JA_BLOW_ACTS) or text in _LONG_BLIND_TEXTS
                or text.endswith(("のブレスを吐いた。", "の呪文を念じた。", "の呪文を唱えた。"))):
            return False
    return False


def _observe_short_blind(policy, snapshot) -> None:
    """Remember a light/darkness blindness until sight returns, the floor changes,
    another blindness is added or it outlasts the longest such blindness."""
    player = snapshot.player
    onset = getattr(policy, _SHORT_BLIND, None)
    if player.blind and _short_blind_source(snapshot.messages):
        setattr(policy, _SHORT_BLIND, (snapshot.floor_key, snapshot.turn))
        return
    if onset is None:
        return
    if (not player.blind or onset[0] != snapshot.floor_key
            or snapshot.turn - onset[1] > SHORT_BLIND_MAX_GAME_TURNS
            or any(unseen_strike.message_text(message) in _LONG_BLIND_TEXTS
                   for message in snapshot.messages)):
        setattr(policy, _SHORT_BLIND, None)


def short_blind_holds(policy, snapshot) -> bool:
    """A light/darkness blindness at high HP, which no cure is drunk for.

    Owner 2026-11-10 (G1 of n1-a life-504): 「HP が高く、光・閃光・暗黒のブレスによる短い
    盲目なら治療薬を使わず、隣の敵は殴り、いなければ治るまで待つ。治療薬は罠などの長い盲目や
    HP が減った時のために残す。」  On arrival at 鉄獄24階 (random quest 41) the light hounds'
    flash breaths blinded it thirteen times and it drank nine Cure Critical Wounds and four
    Healing at HP 487-516 of 508-516, each for 3-7 ticks; 17,000 game turns later a gas trap
    blinded it with none left.  HP is high while the loss is short of the owner's 「体力が減って
    いる」 line of 2026-11-04 (a loss of 1/3 of max HP, ``_heavy_loss``).  A confusion or a cut
    on the same board is still treated: the potion is for them."""
    player = snapshot.player
    onset = getattr(policy, _SHORT_BLIND, None)
    return bool(player.blind and onset is not None and onset[0] == snapshot.floor_key
                and snapshot.turn - onset[1] <= SHORT_BLIND_MAX_GAME_TURNS
                and not player.confused and not player.cut
                and not _heavy_loss(player.max_hp - player.hp, player.max_hp))


def short_blind_key(policy, snapshot, hostiles) -> str | None:
    """While ``short_blind_holds``: strike the adjacent hostile, else the unseen
    attacker whose blow landed, else wait for sight (owner 2026-11-10 G1)."""
    if not short_blind_holds(policy, snapshot):
        return None
    adjacent = [monster for monster in hostiles if monster.distance <= 1]
    answer = combat_answer.adjacent_attack(policy, snapshot, adjacent, SHORT_BLIND_MELEE_REASON)
    if answer is not None:
        return answer.key
    strike = unseen_strike.key(policy, snapshot, hostiles, SHORT_BLIND_STRIKE_REASON,
                               blow_landed=unseen_strike.blow_on_board(snapshot))
    if strike is not None:
        return strike
    policy.last_reason = SHORT_BLIND_WAIT_REASON
    return WAIT_KEY


def observe(policy, snapshot) -> None:
    """Latch the blindness when the board after a cure shows it again; the same
    for the confusion."""
    _observe_confusion(policy, snapshot)
    _observe_attacker(policy, snapshot)
    _observe_short_blind(policy, snapshot)
    player = snapshot.player
    if not player.blind or getattr(policy, _LATCH, None) != snapshot.floor_key:
        setattr(policy, _LATCH, None)
    pending = getattr(policy, _PENDING, None)
    if pending is None or snapshot.turn <= pending[1]:
        return
    setattr(policy, _PENDING, None)
    if (pending[0] == snapshot.floor_key and player.blind
            and game_messages.shows(snapshot.messages, SIGHT_RESTORED)):
        setattr(policy, _LATCH, snapshot.floor_key)
        setattr(policy, _LATCH_BLOW, _blinding_blow(snapshot.messages))


def _blinding_blow(messages) -> str | None:
    """The blow text printed right before the blindness set in, else None."""
    lines = [game_messages.line_text(message) for message in messages]
    for previous, message in zip(lines, lines[1:]):
        if message == BLINDED:
            return next((act for act in unseen_strike.JA_BLOW_ACTS
                         if previous.endswith(act)), None)
    return None


def _blinder_still_hitting(policy, snapshot) -> bool:
    """The re-blinding blow landed on this board.  No blow named is a blindness
    no blow set (a spell: n1-c life-171, 城65階, 皇帝『レイザーク』's darkness
    storm blinded it again right after the cure): nothing to fight through, so
    the cure is not futile."""
    blow = getattr(policy, _LATCH_BLOW, None)
    return blow is not None and any(
        unseen_strike.message_text(message).endswith(blow) for message in snapshot.messages)


def cure_futile(policy, snapshot) -> bool:
    """Whether this blindness came back right after a cure and its attacker
    can be fought instead (no cure for it): the blow that re-blinded the player
    still lands, and that attacker is remembered beside the player, or an
    unseen one whose melee blow landed on this board has a neighbour to
    strike it in (an unknown one counts while blind, unseen_strike).

    The blow is read from the board, not from an HP loss: n1-c life-156
    (2026-11-07 23:08, 迷宮12階) drank Cure Critical Wounds into five re-blinding
    ヴラスタ bites in a row because each cure's heal outweighed the bite (HP
    196 -> 207 -> 225 -> 229), so no HP loss showed a melee hit."""
    return (getattr(policy, _LATCH, None) == snapshot.floor_key
            and _blinder_still_hitting(policy, snapshot)
            and (bool(blind_strike.remembered_cells(policy, snapshot))
                 or unseen_strike.strike_cell(
                     policy, snapshot, policy._physical_hostiles(snapshot),
                     blow_landed=unseen_strike.blow_on_board(snapshot)) is not None))


def outpacing_blinders(policy, snapshot) -> list:
    """Blind with no resistance to blindness: the awake hostiles beside the player whose blows
    blind and who are faster than the player (``threat_tiers.adjusted_speed``, the speed
    comparison of the escape walk).  Such a monster acts again between the cure and the player's
    next action, so the cure is undone before it buys anything (n1-a life-500, オークの洞窟23階:
    禁断の護り手, speed +20 against +0, blinded the player again on the board right after Cure
    Critical Wounds, 15769-15770).  The ``cure_futile`` latch learns this only after one wasted
    cure; this reads it from the race beforehand.  Owner 2026-11-07 (design 4.2)
    「逃げる手段を取り戻すのが先」 and the 11-08 blind escape (threat_tiers.blind_teleport_key)."""
    from hengbot import teleport_follower, threat_tiers

    player = snapshot.player
    if not player.blind or ability_sources.has_ability(player, "resist_blind"):
        return []
    blinders = []
    for monster in teleport_follower.adjacent(snapshot):
        knowledge = policy._monrace_knowledge.get(monster.race_id)
        if (not monster.asleep and knowledge is not None
                and any(blow.effect == "BLIND" for blow in knowledge.blows)
                and threat_tiers.adjusted_speed(monster) > player.speed):
            blinders.append(monster)
    return blinders


def fight_through_key(policy, snapshot) -> str | None:
    """Strike the attacker instead of the futile cure, else None."""
    player = snapshot.player
    if (not player.blind or player.afraid or not cure_futile(policy, snapshot)
            or player.hp < policy._low_hp_walk_threshold(player.max_hp)
            or not policy._can_fight_in_dungeon(snapshot.floor_key[0])):
        return None
    return (blind_strike.strike_key(policy, snapshot, FIGHT_THROUGH_REASON)
            or unseen_strike.key(policy, snapshot, policy._physical_hostiles(snapshot),
                                 FIGHT_THROUGH_REASON,
                                 blow_landed=unseen_strike.blow_on_board(snapshot)))


def observe_poison(policy, snapshot) -> None:
    """Keep the estimate of the poison timer (see ``POISON_CURE_SHARE``); called once a board,
    after the observation's damage (``_last_damage_amount``)."""
    player = snapshot.player
    if not player.poisoned:
        setattr(policy, _POISON_ESTIMATE, None)
        return
    loss = int(getattr(policy, "_last_damage_amount", 0) or 0)
    onset = any(unseen_strike.message_text(message) in POISON_ONSET
                for message in snapshot.messages)
    remaining = poison_remaining(policy, snapshot)
    if onset or (remaining is not None and loss > POISON_TICK_LOSS_MAX):
        setattr(policy, _POISON_ESTIMATE, ((remaining or 0) + 10 + loss, snapshot.turn))


def poison_remaining(policy, snapshot) -> int | None:
    """The estimated HP the running poison still takes; None when not known (no onset seen by
    this process: a restart while poisoned)."""
    estimate = getattr(policy, _POISON_ESTIMATE, None)
    if not snapshot.player.poisoned or estimate is None:
        return None
    timer, turn = estimate
    return max(0, timer - max(0, snapshot.turn - turn) // GAME_TURNS_PER_TICK)


def poison_cure_due(policy, snapshot) -> bool:
    """Poisoned, and the poison is worth a cure: HP below half (or below the low-HP line,
    ``_low_hp_walk_threshold``, where no rest is taken while poisoned), or the estimated rest of it
    more than ``POISON_CURE_SHARE`` of max HP (supervisor 2026-11-26)."""
    player = snapshot.player
    if not player.poisoned or player.max_hp <= 0:
        return False
    if player.hp < max(player.max_hp * POISON_CURE_HP_RATIO,
                       policy._low_hp_walk_threshold(player.max_hp)):
        return True
    remaining = poison_remaining(policy, snapshot)
    return remaining is not None and remaining > player.max_hp * POISON_CURE_SHARE


def loss_is_an_attack(policy, snapshot) -> bool:
    """The board's observed loss may be a hit's, not only a tick's: not cut (bleeding keeps its
    rule), and not poisoned unless an attack message evidences it or it is more than the poison
    ticks take (``POISON_TICK_LOSS_MAX``).  Before 2026-11-26 any poison excluded the loss (the
    Zombie was never poisoned, so it never mattered)."""
    player = snapshot.player
    if player.cut:
        return False
    return (not player.poisoned
            or getattr(policy, "_unseen_attack_evidence", None) is not None
            or getattr(policy, "_last_damage_amount", 0) > POISON_TICK_LOSS_MAX)


def poison_tick_only(policy, snapshot) -> bool:
    """The board's loss is the poison's tick alone: nothing in view, no attack evidenced."""
    return bool(snapshot.player.poisoned and not snapshot.player.cut
                and getattr(policy, "_took_damage", False)
                and not loss_is_an_attack(policy, snapshot)
                and not snapshot.visible_monsters
                and not policy._physical_hostiles(snapshot))


def poison_cure(policy, snapshot):
    """The cheapest carried cure of the poison: a Potion of Cure Poison, Cure Critical Wounds,
    Healing (not while healing_reserve withholds it), else a Mushroom of Cure Poison; None
    without one."""
    for sval in (SV_POTION_CURE_POISON, SV_POTION_CURE_CRITICAL, SV_POTION_HEALING):
        if ((potion := policy._find_exact_potion(snapshot, sval)) is not None
                and not healing_reserve.withheld(policy, snapshot, potion)):
            return potion
    return next((item for item in snapshot.inventory
                 if item.tval == TVAL_FOOD and item.sval == SV_FOOD_CURE_POISON
                 and item.aware and item.count > 0), None)


def poison_cure_key(policy, snapshot) -> str | None:
    """Drink (or eat) ``poison_cure`` while ``poison_cure_due``, else None.

    Not while a fight is on (a hostile in view, or this board's loss an attack's,
    ``loss_is_an_attack``): the survival rungs (escape, the HP recovery potion) answer that board,
    and the poison is cured on the next quiet one."""
    if not poison_cure_due(policy, snapshot) or policy._physical_hostiles(snapshot):
        return None
    if getattr(policy, "_took_damage", False) and loss_is_an_attack(policy, snapshot):
        return None
    cure = poison_cure(policy, snapshot)
    if cure is None:
        return None
    key = reserved_item_command(policy, snapshot, "eat" if cure.tval == TVAL_FOOD else "quaff",
                                cure)
    if key is not None:
        policy.last_reason = POISON_CURE_REASON
    return key


# --- stun (2026-12-08) ------------------------------------------------------------------------
# Supervisor 2026-12-08 (n1-e life-004, Magic-Eater Lv44, Angband 90F): プチモアイ's plasma breaths
# (BR_PLAS, no sound resistance: effect-player-resist-hurt.cpp:154-156) raised the stun from
# SLIGHT to NORMAL (4896215), HARD (4896250) and UNCONSCIOUS (4896296) over 35 melee decisions with
# ten Cure Critical Wounds carried and none drunk; the player was knocked out (stun > 200,
# timed-effect/player-stun.cpp:7-8; a knocked-out player cannot act, core/player-processor.cpp:
# 310-316) and killed.  Nothing here treated the stun.  The stun is cured before any attack,
# exploration or loot: at HARD or worse, and at NORMAL when it rose on this board or a hostile in
# view stuns an unresisting player (``stun_cure_due``).
STUN_RANK_NORMAL = 2  # PlayerStunRank (timed-effect/player-stun.cpp:19-21, stun > 50)
STUN_RANK_HARD = 3    # stun > 100 (:15-17); the stun also lowers INT/WIS from here (decrease_int_wis)
# PlayerStun::get_stun_mes (timed-effect/player-stun.cpp:30-48): printed when the rank rises
# (status/bad-status-setter.cpp:517-538 process_stun_effect), never when it falls.
STUN_RISEN = frozenset({
    "意識が少しもうろうとしてきた。", "You have been slightly stunned.",
    "意識がもうろうとしてきた。", "You have been stunned.",
    "意識がひどくもうろうとしてきた。", "You have been heavily stunned.",
    "頭がクラクラして意識が遠のいてきた。", "You have been unconcious.",
    "あなたはぶっ倒れた！", "You are knocked out!!",
})
# The potions that end a stun, cheapest first (object-use/quaff/quaff-effects.cpp:126-133 and 181:
# cure_critical_wounds and true_healing set_stun(0), spells-status.cpp:395-448; life_stream :292).
# Cure Light and Cure Serious Wounds do not (:338-392).
STUN_CURE_POTIONS = (SV_POTION_CURE_CRITICAL, SV_POTION_CURING, SV_POTION_HEALING,
                     SV_POTION_STAR_HEALING, SV_POTION_LIFE)
# The absorbed powers that end a stun, the cheapest first: Curing (true_healing, cmd-usestaff.cpp:
# 199-204, cmd-zaprod.cpp:119-127), then Healing (cure_critical_wounds, cmd-usestaff.cpp:207-210,
# cmd-zaprod.cpp:129-132).  The absorbed Cure Light Wounds does not (cure_light_wounds).
STUN_CURE_POWERS = (*me_absorbed_substitutes.STUN_ONLY_CURES,
                    ("staff", SV_STAFF_HEALING), ("rod", SV_ROD_HEALING))
STUN_CURE_REASON = "item:cure-stun"
EMERGENCY_STUN_CURE_REASON = "emergency:cure-stun"
# The absorbed stun cure's reason for each caller's absorbed-cure reason (``absorbed_cure_key``).
STUN_REASONS = {ABSORBED_CURE_REASON: STUN_CURE_REASON,
                EMERGENCY_ABSORBED_CURE_REASON: EMERGENCY_STUN_CURE_REASON}


def _stuns(policy, snapshot, monster) -> bool:
    """An awake hostile whose race stuns this player (monrace_knowledge ``STUN_ABILITIES`` and
    ``STUN_BLOW_EFFECTS``, without sound resistance)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return (not monster.asleep and knowledge is not None
            and bool(knowledge.abilities & STUN_ABILITIES
                     or any(blow.effect in STUN_BLOW_EFFECTS for blow in knowledge.blows)))


def stun_cure_due(policy, snapshot) -> bool:
    """The stun is worth a cure now: HARD or worse, or NORMAL when it rose on this board
    (``STUN_RISEN``) or a hostile in view stuns this player (supervisor 2026-12-08)."""
    player = snapshot.player
    rank = me_power_success.stun_rank(player)
    if rank >= STUN_RANK_HARD:
        return True
    if rank < STUN_RANK_NORMAL:
        return False
    if any(unseen_strike.message_text(message) in STUN_RISEN for message in snapshot.messages):
        return True
    return (not ability_sources.has_ability(player, "resist_sound")
            and any(_stuns(policy, snapshot, monster) for monster in policy._physical_hostiles(snapshot)))


def stun_cure_potion(policy, snapshot):
    """The cheapest carried potion that ends the stun (``STUN_CURE_POTIONS``), not one the
    healing reserve withholds; None without one."""
    for sval in STUN_CURE_POTIONS:
        if ((potion := policy._find_exact_potion(snapshot, sval)) is not None
                and not healing_reserve.withheld(policy, snapshot, potion)):
            return potion
    return None


def _absorbed_stun_cure(policy, snapshot) -> tuple | None:
    """The cheapest absorbed stun cure with a charge whose success under this stun
    (me_powers ``stunned_success``: the game's rate with the stun's penalty) reaches the owner's
    80% (me_capability ``RELIABLE_MIN_SUCCESS``).  With no curing potion carried
    (``cure_potion``), the surest one with a charge and any success (a failed cast keeps the
    charge and costs the turn; the stun left alone goes on to the knockout).  Else None.

    The stun's own penalty (STUN_MAGIC_PENALTY: 20 at NORMAL, 30 at HARD) keeps a power at the
    game's 5% floor below 80% from NORMAL on (n1-e life-004's absorbed powers: 96% unstunned,
    76% at NORMAL), so where a potion is carried the potion answers there."""
    from hengbot import me_powers  # import cycle at load

    charged = [(me_powers.stunned_success(policy, snapshot, ident) or 0, ident)
               for ident in STUN_CURE_POWERS
               if me_capability.has(policy, snapshot, *ident)
               and me_capability.charges(policy, snapshot, *ident) > 0]
    reliable = next((ident for success, ident in charged
                     if success >= me_capability.RELIABLE_MIN_SUCCESS), None)
    if reliable is not None or cure_potion(policy, snapshot) is not None:
        return reliable
    success, ident = max(charged, key=lambda each: each[0], default=(0, None))
    return ident if success > 0 else None


def treats(policy, snapshot, *, blind_only: bool = False) -> bool:
    """Whether the player has a status this module treats now."""
    player = snapshot.player
    blind = player.blind and not cure_futile(policy, snapshot)
    return blind or (not blind_only and (player.confused or player.cut
                                         or stun_cure_due(policy, snapshot)))


def note_cure(policy, snapshot) -> None:
    """A status cure was chosen: remember a blindness or confusion cure for the next board."""
    if snapshot.player.blind:
        setattr(policy, _PENDING, (snapshot.floor_key, snapshot.turn))
    if snapshot.player.confused:
        setattr(policy, _CONFUSION_PENDING, (snapshot.floor_key, snapshot.turn))


def low_hp_heal(policy, snapshot, hostiles, *, observed_loss):
    """Below the low-HP threshold, blind or confused: the heal-first potion.

    Owner 2026-11-01 (D57): 「致命傷治癒はHP回復の効果に期待しない。HPが減ったら
    体力回復かテレポート。」  A blind or confused player cannot read the
    teleport, so the heal-vs-teleport rule's potion (_low_hp_heal_first_potion,
    owner 2026-10-03) is drunk; every potion it chooses (Cure Serious,
    Healing, *Healing*, Life -- quaff-effects.cpp) also clears blindness and
    confusion (spells-status.cpp).  n1-c life-103 (2026-11-02 13:47,
    城42階): blind at HP 97/512 beside 濃尾無双『岩本虎眼』
    after a 291-HP round, it drank Cure Critical Wounds (6d8) with Healing
    carried and died two boards later.  None above the threshold, when the
    status does not block reading, or when no heal potion covers the
    next-turn damage: the cheap cure stays first.
    """
    player = snapshot.player
    if (not (player.blind or player.confused)
            or player.hp >= policy._low_hp_walk_threshold(player.max_hp)):
        return None
    return policy._low_hp_heal_first_potion(snapshot, hostiles, observed_loss=observed_loss)


def _heavy_loss(loss: int, max_hp: int) -> bool:
    return loss * _HEAVY_LOSS_DIVISOR >= max_hp


def _hp_recovery_cure(policy, snapshot):
    """The cheapest carried potion that restores HP and clears blindness."""
    for sval in _HP_RECOVERY_CURES:
        if (potion := policy._find_exact_potion(snapshot, sval)) is not None:
            return potion
    return None


def blind_cure_carried(policy, snapshot) -> bool:
    """A potion the bot drinks for blindness is carried (``cure_potion``'s set)."""
    return (policy._find_status_cure_potion(snapshot) is not None
            or _hp_recovery_cure(policy, snapshot) is not None)


def _relapse_on_instant_death(policy, snapshot, instant_death: bool) -> bool:
    """Owner 2026-11-09 D: confused again right after a cure, on the 即死 board."""
    return instant_death and confusion_relapsed(policy, snapshot)


def speed_first_key(policy, snapshot, *, instant_death: bool = False) -> str | None:
    """Blind from an unseen caster's heavy hit, not hasted: the Speed dose
    before the cure (the next decision cures).  Confused again right after a
    cure on the 即死 board (``instant_death``, owner 2026-11-09 D), not hasted:
    the same.  None otherwise, and below the low-HP threshold with an HP
    recovery potion carried: that potion is first."""
    player = snapshot.player
    if _relapse_on_instant_death(policy, snapshot, instant_death):
        if ((player.hp < policy._low_hp_walk_threshold(player.max_hp)
             and _hp_recovery_cure(policy, snapshot) is not None)
                or policy._player_hasted(snapshot)):
            return None
        return speed_dose.key(policy, snapshot, RELAPSE_SPEED_REASON)
    if (not player.blind
            or not _heavy_loss(policy._attributable_observed_loss(snapshot), player.max_hp)
            or (player.hp < policy._low_hp_walk_threshold(player.max_hp)
                and _hp_recovery_cure(policy, snapshot) is not None)):
        return None
    return unseen_strike.spell_speed_key(policy, snapshot)


def _hp_recovery_first(policy, snapshot, *, instant_death: bool = False) -> bool:
    """Blind and heavily hurt with an HP recovery potion carried: that potion
    is the cure (owner 2026-11-04); confused again right after a cure on the
    即死 board and heavily hurt, the same (owner 2026-11-09 D)."""
    player = snapshot.player
    return ((player.blind or _relapse_on_instant_death(policy, snapshot, instant_death))
            and _heavy_loss(player.max_hp - player.hp, player.max_hp)
            and _hp_recovery_cure(policy, snapshot) is not None)


def heals_first(policy, snapshot) -> bool:
    """Blind: the emergency ladder's cure on this board is the HP recovery potion (``low_hp_heal``
    below the low-HP line, else the heavy loss's ``_hp_recovery_first``)."""
    return snapshot.player.blind and (
        low_hp_heal(policy, snapshot, policy._physical_hostiles(snapshot),
                    observed_loss=policy._attributable_observed_loss(snapshot)) is not None
        or _hp_recovery_first(policy, snapshot))


def cure_potion(policy, snapshot, *, instant_death: bool = False):
    """The potion for the treated status: blind and heavily hurt, the cheapest
    carried HP recovery potion (also confused again on the 即死 board,
    ``instant_death``); otherwise the cheap cure first."""
    if _hp_recovery_first(policy, snapshot, instant_death=instant_death):
        return _hp_recovery_cure(policy, snapshot)
    potion = policy._find_status_cure_potion(snapshot)
    if potion is None and stun_cure_due(policy, snapshot):
        potion = stun_cure_potion(policy, snapshot)  # the stun's own list (supervisor 2026-12-08)
    return potion


def cure_mushroom(policy, snapshot):
    """A carried, known mushroom that clears the treated blindness or confusion, else None.

    Only where no curing potion is carried and no absorbed cure is cast: the potion and the
    cast keep their place.  One that clears every treated status first, the narrowest of those
    (a Cure Blindness for blindness alone keeps the Cure Serious Wounds); else one that clears a
    part.  n1-a life-533 (2026-11-22 15:14-15:15, オークの洞窟19階): blind and confused for 145
    turns with no potion left beside the gibbering mouthers, a Mushroom of Cure Serious Wounds
    carried (unknown to it: never identified) and never eaten, until dead."""
    player = snapshot.player
    treated = frozenset(
        status for status, held in (("blind", player.blind and not cure_futile(policy, snapshot)),
                                    ("confused", player.confused)) if held)
    if not treated:
        return None
    best = None
    for item in snapshot.inventory:
        cures = CURE_MUSHROOMS.get(item.sval) if item.tval == TVAL_FOOD else None
        if not item.aware or item.count <= 0 or not cures or not cures & treated:
            continue
        rank = (not treated <= cures, len(cures))
        if best is None or rank < best[0]:
            best = (rank, item)
    return best[1] if best is not None else None


def cure_mushroom_key(policy, snapshot, reason: str) -> str | None:
    """Eat ``cure_mushroom`` (``last_reason`` ``reason``), else None.  The board after it
    decides the escape the status blocked (a scroll is readable again)."""
    mushroom = cure_mushroom(policy, snapshot)
    if mushroom is None:
        return None
    key = reserved_item_command(policy, snapshot, "eat", mushroom)
    if key is not None:
        policy.last_reason = reason
        note_cure(policy, snapshot)
    return key


def _absorbed_cure_castable(policy, snapshot) -> bool:
    """The Magic-Eater's absorbed Cure Light Wounds can clear this blindness now.

    cure_light_wounds sets blindness 0 (spell/spells-status.cpp), and the ``m``
    command refuses only confusion among the statuses (cmd-magiceat.cpp
    do_cmd_magic_eater; input-key-processor.cpp adds NO_MAGIC, anti-magic and
    berserk, magic_eater_devices.power_command_refused), so it is cast blind.
    Confusion, which it does not cure, is left to the potion."""
    player = snapshot.player
    power = me_absorbed_substitutes.CURE_LIGHT
    return (player.blind and not (player.confused or player.hallucinated or player.paralyzed)
            and snapshot.store is None and not power_command_refused(snapshot)
            and me_capability.has(policy, snapshot, *power)
            and me_capability.charges(policy, snapshot, *power) > 0)


def absorbed_cure_key(policy, snapshot, reason: str, *, reserve_held: bool = False) -> str | None:
    """Blind: cast the absorbed Cure Light Wounds before a potion; a stun worth a cure
    (``stun_cure_due``): the absorbed Curing or Healing; else None.

    Owner 2026-11-07 「取り込んだ軽傷の治癒で盲目を治す。」  n1-c life-156
    (迷宮12階) drank its ten Cure Critical Wounds and its Healing into the
    ヴラスタ's bites with the staff's seven charges absorbed and never cast.
    It takes the cheap cure's place: a heavy loss still drinks the HP recovery
    potion first (``cure_potion``), and the callers keep the low-HP heal and
    the Speed dose ahead of it.  ``last_reason`` is ``reason`` with the cast
    suffix, which admits the device key (me_device_attacks_input).  ``reserve_held``: that HP
    recovery potion is withheld (healing_reserve), so the cast cures in its place."""
    if _hp_recovery_first(policy, snapshot) and not reserve_held:
        return None
    if _absorbed_cure_castable(policy, snapshot):
        policy.last_reason = reason + me_absorbed_substitutes.CAST_SUFFIX
        return me_absorbed_substitutes.POWERS[me_absorbed_substitutes.CURE_LIGHT].key
    # Supervisor 2026-12-08: a stun worth a cure takes the absorbed Curing or Healing first
    # (``_absorbed_stun_cure``), as the blindness takes the Cure Light Wounds; blind, the Cure
    # Light Wounds above answers that first and the stun waits for the next board.
    if (not snapshot.player.blind and stun_cure_due(policy, snapshot)
            and (ident := _absorbed_stun_cure(policy, snapshot)) is not None):
        return me_absorbed_substitutes.cast(policy, snapshot, ident, STUN_REASONS.get(reason, reason))
    return None


# Owner 2026-11-22 (verbatim) 「休息が難しいときに取り込んだ回復の力を使うことは許可する」: the absorbed
# powers that restore HP, cheapest first, with the HP one cast restores (the game's mean):
# Cure Light Wounds cure_light_wounds(Dice::roll(2, 8)) (cmd-usestaff.cpp:194-196), the staff's
# Healing cure_critical_wounds(300) (:207-210), the rod's cure_critical_wounds(500)
# (cmd-zaprod.cpp:129-132); the Powerful Activation's larger rolls are never cast here.
ABSORBED_HEALS = (
    (me_absorbed_substitutes.CURE_LIGHT, 9),
    (("staff", SV_STAFF_HEALING), 300),
    (("rod", SV_ROD_HEALING), 500),
)
# Supervisor 2026-12-04 (healing-cl-spam-1204): a power is the rest's replacement only when it closes
# the shortfall in at most this many casts; else the next power, else the caller's leave.  Four
# casts of the staff's Healing (1,200) close any shortfall a character of ours can have (at most
# ceil(0.90 x 1,028) = 926, n1-c life-228's max HP); four of the Cure Light Wounds close 36 HP,
# the top-ups of n1-b life-413 (23 HP, three casts).
ABSORBED_HEAL_MAX_CASTS = 4


def absorbed_heal_key(policy, snapshot, reason: str) -> str | None:
    """Where the rest the HP wants cannot be taken: the cast of an absorbed power that restores
    HP, when the reliable ones (me_capability ``reliable``, the owner's 80% for an absorbed power)
    with their charges left restore it up to the rest's target (``REST_TARGET_HP_RATIO``), else
    None (the caller's leave answers, as before).  The cheapest power that does the job
    (``_closes``: at most ``ABSORBED_HEAL_MAX_CASTS`` casts with its charges, each restoring more
    than the hit this board took), else None; ``last_reason`` is ``reason`` with the cast suffix.

    n1-b life-413 and n1-c life-219 (Angband 80F, 2026-11-22): 11 of 61 visits ended in the
    esp-threat Recall at 60-85% HP (policy_combat ``_esp_threat_rest_key``: awake strong monsters
    known only by telepathy interrupt every rest), each with 17-19 charges of the absorbed Cure
    Light Wounds at 95%.

    n1-b life-427 (Angband 94F, 2026-12-04 06:10-06:26, game turns 11929960-11930041): at
    HP 455/731 the 203 short of the target were cast as the Cure Light Wounds (57 charges, 98%) 19
    times, a カオス・ハウンド's breath known only by detection took 114 back, and 13 more casts
    followed until the loop detector stopped the bot; the staff's Healing (5 charges, 83%) and the
    rod's were never cast (tests/test_n1b_427_cl_spam_1204_recorded.py)."""
    player = snapshot.player
    shortfall = ceil(REST_TARGET_HP_RATIO * player.max_hp) - player.hp
    if shortfall <= 0:
        return None
    incoming = policy._attributable_observed_loss(snapshot)
    for ident, heal in ABSORBED_HEALS:
        if (me_capability.has(policy, snapshot, *ident)
                and me_capability.reliable(policy, snapshot, ident)
                and _closes(heal, me_capability.charges(policy, snapshot, *ident), shortfall, incoming)):
            return me_absorbed_substitutes.cast(policy, snapshot, ident, reason)
    return None


def _closes(heal: int, charges: int, shortfall: int, incoming: int) -> bool:
    """A power restoring ``heal`` a cast closes ``shortfall`` with its ``charges``: in at most
    ``ABSORBED_HEAL_MAX_CASTS`` casts, and each cast restores more than ``incoming`` (the HP the
    hit this board took; a cast that heals less than a hit it stands under is no answer)."""
    casts = -(-shortfall // heal)
    return heal > incoming and casts <= min(charges, ABSORBED_HEAL_MAX_CASTS)


def blind_missile_supply_key(policy, snapshot, hostiles) -> str | None:
    """Blind with no cure, hit only by an unseen missile or spell, about to walk.

    Owner 2026-11-04: 「ダメージ量で判断し、通常加速や体力回復を使用する場面で使用。
    脅威度が低ければ歩いて離れる。」  The rules that normally spend these supplies judge
    the loss: the low-HP heal, the heavy spell's dose and the strong fight's dose.
    None lets the walk go on.  A melee blow is answered by unseen_strike instead.
    """
    if (not snapshot.player.blind or cure_potion(policy, snapshot) is not None
            or _absorbed_cure_castable(policy, snapshot)
            or unseen_strike.hit_in_melee(policy, snapshot)):
        return None
    loss = policy._attributable_observed_loss(snapshot)
    if loss <= 0:
        return None
    potion = low_hp_heal(policy, snapshot, hostiles, observed_loss=loss)
    # Supervisor 2026-12-03 (healing_reserve): the absorbed Healing (cast blind) heals first; the
    # reserve's potion is not drunk here, the doses below answering as without a potion.
    cast, potion = healing_reserve.answer(policy, snapshot, potion)
    if cast is not None:
        return cast
    if potion is not None:
        policy.last_reason = "item:heal"
        return reserved_item_command(policy, snapshot, "quaff", potion)
    return speed_first_key(policy, snapshot) or policy._strong_fight_speed_key(
        snapshot, hostiles, loss)


def status_cure_key(policy, snapshot, *, blind_only: bool = False) -> str | None:
    """Quaff the status cure for the player's blindness (or any treated status),
    after the Speed dose a heavy unseen spell asks for."""
    if not treats(policy, snapshot, blind_only=blind_only):
        # Poison alone: its own cure, when worth one (``poison_cure_due``).
        return None if blind_only else poison_cure_key(policy, snapshot)
    if (speed := speed_first_key(policy, snapshot)) is not None:
        return speed
    if (strike := confusion_fight_key(policy, snapshot)) is not None:
        return strike  # supervisor 2026-12-07: the cure is undone by a faster confuser
    # Supervisor 2026-12-03 (healing_reserve): the HP recovery potion a heavy loss would cure with
    # waits for the absorbed Healing (it cures and heals as much) always, and while a gate ahead
    # counts it, it is not drunk at all: the absorbed Cure Light Wounds and the Cure Critical
    # Wounds potion cure as for a light loss.  Outside the reserve the heavy loss keeps the owner's
    # 2026-11-04 「盲目の状態では致命傷の治癒より体力回復の薬を優先」 over the cheaper cures.
    held = cure_potion(policy, snapshot)
    if (healing_reserve.prefer_cheaper(policy, snapshot, held)
            and (cast := healing_reserve.absorbed_heal_key(policy, snapshot, held)) is not None):
        note_cure(policy, snapshot)
        return cast
    reserve_held = held is not None and healing_reserve.withheld(policy, snapshot, held)
    if (cast := absorbed_cure_key(policy, snapshot, ABSORBED_CURE_REASON,
                                  reserve_held=reserve_held)) is not None:
        note_cure(policy, snapshot)
        return cast
    if short_blind_holds(policy, snapshot):
        return None  # owner 2026-11-10 G1: the potion is kept (short_blind_key)
    potion = policy._find_cure_critical_potion(snapshot) if reserve_held else cure_potion(policy, snapshot)
    if potion is None:
        return cure_mushroom_key(policy, snapshot, CURE_MUSHROOM_REASON)
    policy.last_reason = (
        "item:cure-critical"
        if potion.sval == SV_POTION_CURE_CRITICAL
        else "item:cure-status-healing"
    )
    key = reserved_item_command(policy, snapshot, "quaff", potion)
    if key is not None:
        note_cure(policy, snapshot)
    return key


def wait_for_sight_key(policy, snapshot, reason: str, *, producer: str) -> str | None:
    """Rest out a blindness no carried cure treats before acting on the map.

    n1-b life-294 (2026-11-02 13:14, Yeek cave 1F): a gas trap blinded the
    mining warrior (trap.cpp TrapType::BLIND, 25-74 turns) with no Cure
    Critical Wounds carried.  A blind player's map is not updated, so the
    floor work went on against the board from before the blindness: it dug
    a vein it had already dug (cmd-tunnel.cpp 「そこは掘れない。」, no turn
    spent, a stalled command), stepped back onto the trap (blinded again),
    and waited with '5' at one cell until the cell guard stopped it.
    ``R&`` rests until ``is_fully_healthy`` (player-processor.cpp), which
    includes sight.  The survival rungs run before this (a carried cure is
    quaffed, an unseen attacker is struck); when something hits or is in
    sight, or the player is too hungry to rest, nothing is returned.
    """
    player = snapshot.player
    if (not player.blind or snapshot.dungeon_level < 1
            or getattr(policy, "_took_damage", False)
            or policy._physical_hostiles(snapshot)
            or player.food_state not in _REST_FOOD_STATES):
        return None
    policy.last_reason = reason
    policy._offer_execution(
        REST_MACRO, producer=producer, work_id=reason,
        next_step="player.rest", expected_effect="sight-restored",
    )
    return REST_MACRO


DUNGEON_WAIT_SIGHT_REASON = "blind:wait-sight"
DUNGEON_UNSEEN_BLOW_REASON = "blind:unseen-strike"


def _floor_owned_elsewhere(policy) -> bool:
    """The latched town return and the income run answer a blind board themselves."""
    return (getattr(policy, "_returning_to_town", False)
            or getattr(policy, "_fundraising_mode", None) in {"mine", "scavenge"})


def dungeon_unseen_blow_key(policy, snapshot, hostiles) -> str | None:
    """Blind and hit in melee by an unseen attacker on this board, with no visible
    hostile beside the player: strike back, the remembered cell first, else a free
    neighbour (an unknown one too while blind).

    Owner 2026-11-07 「盲目で周りが分からない時は分からない隣のマスにも攻撃する。」 and
    2026-11-03 「見えない敵に噛まれ…また盲目なら攻撃」.  The strike lived in the survival
    ladders, the latched return and the wait rewrite; above the emergency line the
    floor work answered the blow.  n1-a life-504 (2026-11-10, 鉄獄24階, random quest
    41 with its exit lock held): blind, punched by unseen summons at HP 367 and 338,
    it searched in place (``s``) instead of striking.  A visible adjacent hostile is
    left to the melee rungs above; the return and the income run keep their own
    strikes."""
    player = snapshot.player
    if (not player.blind or _floor_owned_elsewhere(policy)
            or not unseen_strike.hit_in_melee(policy, snapshot)
            or any(monster.distance <= 1 for monster in hostiles)):
        return None
    return (blind_strike.strike_key(policy, snapshot, DUNGEON_UNSEEN_BLOW_REASON)
            or unseen_strike.key(policy, snapshot, hostiles, DUNGEON_UNSEEN_BLOW_REASON))


def dungeon_wait_for_sight_key(policy, snapshot) -> str | None:
    """The dungeon's own rest until sight returns, below the survival and combat rungs.

    Owner 2026-11-07 「敵がいなくなったら目が見えるまで休む。」  The rest lived only in
    the latched town return and the income run; n1-a life-504 (2026-11-10, 鉄獄24階,
    random quest 41) was blinded by a gas trap (trap.cpp TrapType::BLIND, 25-74
    turns) with no cure carried and hunted, searched and explored blind for 32
    boards: a dart trap, a thief, the dart trap again, a poison trap and the
    TY_CURSE trap whose summons killed it.  Blind, with no unseen attacker left on
    the floor (``attacker_gone``) and nothing hitting or in sight
    (``wait_for_sight_key``), the floor work waits for sight.  The escapes that
    work blind, the cure, the strike at an unseen biter and the melee against an
    adjacent hostile are rungs above this one.  The latched town return and the
    income run keep their own rest (return:wait-sight, fundraise:wait-sight)."""
    if not attacker_gone(policy, snapshot) or _floor_owned_elsewhere(policy):
        return None
    return wait_for_sight_key(policy, snapshot, DUNGEON_WAIT_SIGHT_REASON, producer="survival")
