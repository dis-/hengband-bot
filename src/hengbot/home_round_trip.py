"""No item goes Home -> pack -> Home (or pack -> Home -> pack) within one town visit.

The visit-level invariant behind ``pack_carry`` (MAINTAINABILITY.md rules 2, 3): whatever owner
asks for the second transfer, the transfers of one town visit are recorded here and the reverse
of a recorded transfer is refused.  The refused owner is settled for the visit: its take or
deposit is not offered, so no route walks to the Home for it; nothing stops.

Recorded: the queued Home takes (``_atomic_home_withdraw_dispatch_key``'s home-pending-item: a
take to carry for the departure) and every Home deposit composed outside an equipment
transaction.  Not recorded or refused: the equipment transactions (their slot round trips are
the equipment visit journal's, equipment_visit_journal), the identification errands (an
identified piece is a new name; spare_gear ``taken_back`` keeps an unchanged one from being
taken again).

Earlier instances of the class: n1-a life-536 2026-11-24 (b6b412924f, the weight deposit and the
combat-weapon take), n1-c life-223 2026-11-26 (d536312587, the *Identify* takes), n1-a life-546
2026-11-30 (the Potion of Resistance, pack_carry).
"""
from __future__ import annotations

from typing import Any

from hengbot.item_identity import memory_identity_of_signature

# {remembered item identity (a discount or an inscription aside): directions recorded this town
# visit}, with the visit epoch.
TRANSFERS = "_home_round_trips"

# The weight relief's hold reason for a stack this visit took out (policy_home
# ``_weight_deposit_holds``): the relief's route and the Home page read the same refusal.
HOLD = "home-round-trip"

WITHDRAW = "withdraw"
DEPOSIT = "deposit"
OPPOSITE = {WITHDRAW: DEPOSIT, DEPOSIT: WITHDRAW}


def _transfers(policy: Any) -> dict:
    epoch = getattr(policy, "_town_visit_epoch", None)
    record = getattr(policy, TRANSFERS, None)
    if record is None or record[0] != epoch:
        record = (epoch, {})
        setattr(policy, TRANSFERS, record)
    return record[1]


def note(policy: Any, signature: Any, direction: str) -> None:
    """A Home transfer of ``signature`` in ``direction`` was composed this visit."""
    _transfers(policy).setdefault(memory_identity_of_signature(signature), set()).add(direction)


def reverses(policy: Any, signature: Any, direction: str) -> bool:
    """Whether a transfer in ``direction`` would undo one this visit already made."""
    return OPPOSITE[direction] in _transfers(policy).get(memory_identity_of_signature(signature), ())


def deposit_refused(policy: Any, item: Any, board: Any = None) -> bool:
    """The pack stack ``item`` came out of the Home this visit: it is not put back, unless the
    take's purpose is moot on ``board`` (``purpose_moot``)."""
    return (reverses(policy, policy._item_signature(item), DEPOSIT)
            and not purpose_moot(policy, board, item))


def purpose_moot(policy: Any, board: Any, item: Any) -> bool:
    """Whether the purpose a stack was taken out for this visit is gone on ``board``.

    A digger is taken out only for the mining kit (town_pack_budget ``mining_kit_reserve_use``)
    or a quest's wall breach: once no digging mining set is open (``DIGGING_MINING_MODES``: the
    set ended in town, the run will not happen) and no reservation keeps it, putting it back is
    no round trip but the abandoned kit going home (MAINTAINABILITY.md rules 2, 3).  Any other
    stack keeps the visit's refusal.
    """
    from hengbot.town_pack_budget import DIGGING_MINING_MODES
    return (board is not None and bool(getattr(item, "is_digging_tool", False))
            and policy._fundraising_mode not in DIGGING_MINING_MODES
            and policy._retention_reservation(board, item) <= 0)


def take_refused(policy: Any, item: Any) -> bool:
    """The Home stack ``item`` went into the Home this visit: it is not taken out again."""
    return reverses(policy, policy._item_signature(item), WITHDRAW)
