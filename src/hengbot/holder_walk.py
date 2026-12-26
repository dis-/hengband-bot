"""A town holder's interrupted walk, and the decision after a holder's release (2026-12-26).

n1-b life-472 (2026-12-26 12:12, decision 33773) stopped on no-key-exhausted.  The equipment
transaction's walk to the Home (``equipment-transaction:travel-home``, the Home catalogue it owes)
was cut short by a town monster's message.  policy ``_choose_key``'s interrupted-entry branch
sent the walk again itself, under the store router's name (``store:entry-interrupted-replan``),
and returned the approach's answer whatever it was; the approach yielded to the town's holder,
which was the owner of that very walk, so the answer was None and the owner was never asked.
The progress seam then found the holder with nothing unresolved, released it and ended the
decision with no key.  The game sends no board until a key comes: the bot halts.

* ``owns_interrupted_walk``: the approach yielded to the holder whose own posted key was the
  interrupted walk.  The branch then goes on to the ladder, where that owner sends its walk
  again (or fights, waits, sells first ... as on any other board).
* ``open_claims`` / ``begin_again``: a decision that released a holder and has no key is decided
  again by the remaining owners on the same board.  A pass repeats only after a release, and a
  claim is released once, so the claims open at the start bound the passes.
"""

from __future__ import annotations

from typing import Any

from hengbot import approach_answer
from hengbot.town_hold import cancel_unbound_execution_delegations, standing_claim, suspended_claims

RELEASED_PREFIX = "ownership:holder-released:"


def owns_interrupted_walk(policy: Any, posted_sequence: int | None) -> bool:
    """The approach just yielded to the holder that posted the key of ``posted_sequence``."""
    answer = approach_answer.latest(policy)
    holder = standing_claim(policy)
    if (answer is None or answer.kind is not approach_answer.ApproachKind.YIELDED
            or posted_sequence is None or holder is None or not holder.is_open
            or answer.holder_claim_id != holder.claim_id or holder.execution is None):
        return False
    return (holder.execution.operation_ref or "").startswith(f"decision:{posted_sequence}:")


def open_claims(policy: Any) -> frozenset[int]:
    """The ids of the town hold's open claims, standing and suspended."""
    standing = standing_claim(policy)
    return frozenset(claim.claim_id
                     for claim in ((standing,) if standing is not None else ())
                     + tuple(suspended_claims(policy))
                     if claim.closed is None)


def released_without_key(policy: Any, key: Any, open_before: frozenset[int]) -> bool:
    """This pass released a holder and has no key: the game waits, nobody has answered."""
    return (key is None and (policy.last_reason or "").startswith(RELEASED_PREFIX)
            and bool(open_before - open_claims(policy)))


def begin_again(policy: Any) -> None:
    """Clear what the keyless pass declared; the next pass is the same decision.

    The slots are the per-decision ones ``choose_key`` opens; ``_choose_key`` counts the
    decision itself, so its count is taken back and the log keeps one number per board.
    """
    cancel_unbound_execution_delegations(policy)
    policy._decision_goal = None
    policy._decision_expectation = None
    policy._decision_non_discardable = None
    policy._decision_triggers = None
    policy._decision_sequence -= 1
