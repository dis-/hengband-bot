"""Is the loot under the player being worked through?  (cli's cell window)

A pile is worked through in stages: an object on the floor is picked up, an unidentified object
in the pack is identified, an identified object is destroyed (or kept).  ``remaining`` counts the
stages the board still shows on the player's cell and in the pack: three for each object on the
cell (the grid's object_count), two for each unidentified pack entry, one for each identified one.
Each loot step that does something takes at least one stage away: a pick-up moves an object from
the floor into the pack (3 -> 2 or 1), an identification makes an entry known (2 -> 1), a
destruction removes an entry (1 -> 0, or 2 -> 0).  A step that does nothing leaves the count as
it was: a failed cast (「呪文をうまく唱えられなかった！」), a pick-up with a full pack that takes
nothing (「もうザックには床にあるどのアイテムも入らない。」), an identification that names an
object already known.  A drop gives stages back (1 -> 3).

``advanced``: the board, on the same cell of the same floor as the previous guarded board, shows
fewer stages than that board did.  The driver's cell window (cli ``_cell_window_entry``) neither
counts such a decision nor clears the window: a run of advancing boards is bounded by the stages
at its start (every one takes at least one away and none can go below 0), and any step that gives
stages back or does nothing is counted as before, so a pick-up/drop cycle of one object is still
caught after its drops fill the window.  Clearing on progress would let a cycle with one advancing
step per turn of the cycle empty the window forever.

n1-e life-011 (Angband 95F, 2026-12-14 02:39): after a powered *Destruction* the character killed
a stream of dragons on (58,122) and then worked through four piles of 6 to 7 objects on (56,120)
(57,121) (57,122) (58,122): 40 decisions of pick-up, identification by the absorbed power,
autodestroy and junk destruction, each board naming a newly picked, identified or destroyed object,
and the window (40 decisions on at most 6 cells) stopped it as confined.
"""
from __future__ import annotations

# The stages an object still has to go through (module docstring).
FLOOR_STAGES = 3
UNIDENTIFIED_STAGES = 2
IDENTIFIED_STAGES = 1


def remaining(snapshot) -> int | None:
    """The loot stages the board shows on the player's cell and in the pack; None when the
    board does not report the player's grid."""
    grid = snapshot.grid_at(snapshot.player.position)
    if grid is None:
        return None
    pack = sum(UNIDENTIFIED_STAGES if not item.known else IDENTIFIED_STAGES
               for item in snapshot.inventory)
    return FLOOR_STAGES * grid.object_count + pack


def advanced(previous, snapshot) -> bool:
    """The board shows fewer loot stages than the previous guarded board on the same cell."""
    if previous is None or previous.floor_key != snapshot.floor_key:
        return False
    if previous.player.position != snapshot.player.position:
        return False
    before, after = remaining(previous), remaining(snapshot)
    return before is not None and after is not None and after < before
