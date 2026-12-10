"""Quest 25: while the tome lives, no walk of the plan crosses its fire for another target.

Supervisor 2026-12-10 (n1-e life-008, S1).  A nexus breath threw the player into the south-east
sealed room (「右」, quest25_sealed_room); after the pen shots its hall step (``_rest_of_hall``:
the quylthulgs first) walked from the room's door [10,15] across the great hall to the
quylthulgs' stands [5,2]/[5,1].  Every cell of that walk is in the fire of Raal's Tome of
Destruction (557, [9,8]); it was never seen, the board read quiet, and HP fell 693 -> 66 on the
way (decisions 203793-203811, the death at 11:33:56).

The rule (``crosses``, asked by quest25_battle_walk ``_walk`` for every plan walk that is not for the
tome itself): a walk through the tome's fire (geo.fire_cells of its grid) -- in it after the start,
out of it at the end -- is not taken while the tome lives (``_tome_done``); the tome is killed first
instead (``key``).  A walk to a stand in the fire stays the plan's own (``crosses``).

 * the stand: of the cells with a line of fire to the tome's grid (geo.line_cells, within
   MAX_SPELL_RANGE, projectable both ways), the nearest by walk, then the one least exposed to
   the other live casters' fire (the druj's, the quylthulgs' lines left), then the cell -- read
   from the map, not named (from [10,15] it is [9,15], distance 7);
 * there, seen: the haste, then the strongest attack at it (``_fire_at``);
 * unseen or dark: the room's light through quest_room_light (``light_room_key``: the carried
   Enlightenment potion, else the plan's light -- the absorbed or carried Light, the
   Illumination rod -- once per room), then the existing unseen-target rule ``_unseen_fire``
   (owner 2026-11-09 Q1 「見えない時は矢を撃たない」: an attack aimed at its grid, else the walk to a
   cell that sees it);
 * damaged with no kill within the quest's horizon (``_hopeless``): out of the fire and the
   rest there (``_withdraw``), as the tome phase itself does.

The walk to the stand is the tome's (``for_tome``), so the gate does not ask itself again.
"""

from __future__ import annotations

from hengbot import quest25_geometry as geo, quest_exposure, quest_room_light
from hengbot.quest25_battle_board import _Ctx, _druj_done, _placed, _tome_done

TOME_FIRST_REASON = "quest25:tome-first-walk"
TOME_LIGHT_REASON = "quest25:tome-first-light"


def _tome(ctx: _Ctx):
    return _placed(ctx, geo.TOME)


def tome_fire(ctx: _Ctx) -> frozenset:
    """The tome's fire while it lives, else none."""
    tome = _tome(ctx)
    if tome is None or _tome_done(ctx):
        return frozenset()
    return geo.fire_cells(ctx.open_terrain(), (tome,))


def crosses(ctx: _Ctx, path) -> bool:
    """The walk goes through the tome's fire: it enters it after its start and ends out of it.

    A walk that ends in the fire is to a stand the owner's plan shoots from there (phase 2's
    sight of the pen, 2026-11-09 「見えるマスへ移って撃つ」; phase 3's direct shot at the
    quylthulg [9,9], 2026-11-06 「加速して直接撃つ」): those stay the plan's."""
    fire = tome_fire(ctx)
    return (bool(fire) and tuple(path[-1]) not in fire
            and any(tuple(cell) in fire for cell in path[1:]))


def _other_fire(ctx: _Ctx) -> frozenset:
    """The other live casters' fire: the druj's, and the quylthulgs' lines left."""
    terrain = ctx.open_terrain()
    quyls_left = ctx.kills(geo.QUYL) < geo.ROSTER[geo.QUYL]
    cells = set()
    for cell, race in ctx.navigator.battlefield.monster_placements:
        if race == geo.DRUJ and not _druj_done(ctx):
            cells |= geo.fire_cells(terrain, (cell,))
        elif race == geo.QUYL and quyls_left and cell not in ctx.battle.quyls_done:
            cells |= geo.line_cells(terrain, cell)
    return frozenset(cells)


def stands(ctx: _Ctx) -> list:
    """The standable cells with a line of fire to the tome's grid, both ways."""
    tome = _tome(ctx)
    terrain = ctx.open_terrain()
    return sorted(cell for cell in geo.line_cells(terrain, tome)
                  if ctx.terrain.get(cell) in {"floor", "door"}
                  and quest_exposure.projectable(terrain, cell, tome))


def stand(ctx: _Ctx):
    """The nearest stand by walk, then the least exposed to the other casters, then the cell."""
    from hengbot.quest25_battle_walk import _path

    others = _other_fire(ctx)
    best = None
    for cell in stands(ctx):
        if cell == ctx.here:
            length = 0
        else:
            path = _path(ctx, {cell})
            if len(path) < 2:
                continue
            length = len(path) - 1
        rank = (length, cell in others, cell)
        if best is None or rank < best:
            best = rank
    return None if best is None else best[2]


def _damage(ctx: _Ctx, tome, seen: bool) -> float:
    from hengbot.quest25_battle_attack import _fire_options

    return max((row[0] for row in _fire_options(ctx, tome, geo.TOME, missiles=seen)), default=0.0)


def fighting(ctx: _Ctx) -> bool:
    """On a cell with a line of fire to the live tome, an attack at it from here, and its kill
    within the quest's horizon (``_hopeless`` not): the fire's withdrawal (quest25_battle_walk
    ``_out_of_fire_key``) leaves the shots to the tome's own rule, which withdraws when hopeless."""
    from hengbot.quest25_battle_rooms import _hopeless, _tome_hp

    if not tome_fire(ctx) or ctx.here not in stands(ctx):
        return False
    tome = _tome(ctx)
    seen = any(monster.race_id == geo.TOME for monster in ctx.seen_hostiles())
    damage = _damage(ctx, tome, seen)
    return damage > 0 and not _hopeless(ctx, _tome_hp(ctx), damage)


def key(ctx: _Ctx) -> str | None:
    """The tome first: to its stand, then the attack (seen) or the light and the unseen rule."""
    from hengbot.quest25_battle_attack import _fire_at, _haste
    from hengbot.quest25_battle_rooms import _hopeless, _tome_hp
    from hengbot.quest25_battle_walk import _unseen_fire, _walk, _withdraw

    tome = _tome(ctx)
    target = stand(ctx)
    if target is None:
        return None
    if ctx.here != target:
        return _walk(ctx, {target}, TOME_FIRST_REASON, for_tome=True)
    seen = any(monster.race_id == geo.TOME for monster in ctx.seen_hostiles())
    damage = _damage(ctx, tome, seen)
    if damage > 0 and _hopeless(ctx, _tome_hp(ctx), damage):
        return _withdraw(ctx)
    if seen:
        return _haste(ctx) or _fire_at(ctx, tome, geo.TOME)
    light = quest_room_light.light_room_key(
        ctx.policy, ctx.snapshot, ctx.navigator, ctx.open_terrain(), TOME_LIGHT_REASON)
    if light is not None:
        return light
    return _unseen_fire(ctx, tome, geo.TOME, seen=False)
