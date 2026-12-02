#!/usr/bin/env python3
"""Fail on a departure leaf whose rescue is empty without a recorded reason here.

usage: PYTHONPATH=src python scripts/empty_rescue_lint.py

The town end names its stop on a failed departure leaf only after the leaf's rescues
(hengbot.departure_rescues.RESCUES) gave no key (MAINTAINABILITY.md rule 2).  A row with no
action stops the visit on the leaf's first failure.  n1-a life-546 2026-12-02 10:47
(town:blocked:survival:equipment_transfer_clear): the row said "settles on its own board", but
the open equipment session was never handed its turn, and the same leaf had stopped n1-b life-411
on 2026-11-21.  ``departure_rescue_lint.py`` accepts any written stop reason; this lint keeps the
rows without an action to the list below, each with why the town end may stop there.  A new
empty row, or one the list names that has gained an action or left the table, fails (0 gaps;
the list is an allow-list, scripts/allowlist_growth.py reports its growth).
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

# leaf -> why a failure of it may stop the visit without a rescue action (2026-12-02 audit,
# jsonlog/town-work-audit-1202.md cause D).  No recorded halt asks more of these yet.
ALLOWED = {
    "spare_gear_stowed": "never stops a visit: gather_town_end drops it",
    "destruction_staff_settled": "never stops a visit: gather_town_end drops it",
    "quest_carry_ready": "always ready: the quest-entry contract owns quest carry",
    "home_batch_review_clear": "settles on the Home page; a review outliving the visit is the town plan's",
    "departure_home_batch_review_clear": "settles on the Home page; a review outliving the visit is the town plan's",
    "home_candidate_resolved": "identification_wait.release answers it before the stop (owner 2026-11-03)",
    "digger_withdrawal_resolved": "bounded by the digger's own fallback buy (_digger_buy_fallback_available)",
    "free_pack_slots_ready": "the space owners (Home deposit, sale, destroy) answer before the town end",
    "organization_complete": "the organization sale answers before the town end",
    "equipment_departure_ready": "the equipment transaction owns it; its exhaustion is a named stop",
    "combat_weapon_ready": "the town re-arm answers it in town_end_key (reclaim_at_town_end)",
    "teleport_items_safe": "the equipment transaction owns it; its exhaustion is a named stop",
    "home_catalog_ready": "the Home scan owns it; an unroutable Home defers it",
    "identification_need_clear": "the identification owner answers before the town end",
    "departure_identification_need_clear": "the identification owner answers before the town end",
    "depth_abilities": "town_end_key's swap and abort_rewear_key answer it; then the fundraising (owner 2026-10-19)",
    "equipment_observed": "a board defect: the equipment channel was not observed",
    "store_transfer_clear": "an in-flight store transfer settles on its own store page (rescue_key never runs on one)",
}


def problems() -> list[str]:
    sys.path.insert(0, str(ROOT / "src"))
    from hengbot.departure_rescues import RESCUES
    found = []
    for leaf, rescue in sorted(RESCUES.items()):
        if not rescue.actions and leaf not in ALLOWED:
            found.append(f"RESCUES: {leaf!r} has no rescue action and no ALLOWED reason")
    for leaf in sorted(ALLOWED):
        if leaf not in RESCUES:
            found.append(f"ALLOWED: {leaf!r} is no RESCUES row (stale)")
        elif RESCUES[leaf].actions:
            found.append(f"ALLOWED: {leaf!r} has rescue actions now (remove it)")
    return found


def main() -> int:
    found = problems()
    for problem in found:
        print(f"empty-rescue-lint: {problem}")
    print(f"empty-rescue-lint: {len(ALLOWED)} allowed empty rows, {len(found)} gap(s)")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
