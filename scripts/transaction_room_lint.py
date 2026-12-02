#!/usr/bin/env python3
"""Fail when a module other than the owner answers "may this swap step use the pack's reserve".

MAINTAINABILITY.md rule 3 (2026-12-02, the town-work audit's cause 1): the room an equipment
transaction's steps may fill is decided once, when the plan is admitted
(town_pack_budget ``transaction_room``, recorded on the plan by equipment_capacity), and every
step's admission reads it (town_pack_budget ``transaction_step_fits`` /
``transaction_reserve_use``).  Before, the plan, the executor, the Home take and the release each
added their own exception (e64c6bbb70, e00a35b353, e3615c4c42), and the plan admitted steps the
executor refused (n1-a life-546 2026-12-02 01:55, 03:01, 10:45).

A finding, in ``src/hengbot`` outside the owner ``town_pack_budget.py``, is:

* a call of ``permits(...)`` with a ``reserve_used=`` keyword (a reserve exception of its own);
* any call of ``permits(...)`` in an equipment module (``EQUIPMENT_MODULES``: the swap's steps
  read ``transaction_step_fits``);
* ``PACK_CAPACITY - <name>`` in an equipment module where the name is a reserve
  (``RESERVE_NAME``): a capacity of its own (the plan's comes from ``transaction_capacity``);
* a reference to a retired per-site exception (``RETIRED``) or to the owner's room constants.

Allowed sites (``ALLOWED``) carry their reason; there is no baseline to raise.

usage: PYTHONPATH=src python scripts/transaction_room_lint.py
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
OWNER = "town_pack_budget.py"
LABEL = "transaction-room-lint"
EQUIPMENT_MODULES = re.compile(
    r"^(equipment_[a-z0-9_]+|policy_equipment|warrior_optimization|slot_lending|mining_loadout)\.py$")
RESERVE_NAME = re.compile(r"RESERVE|FREE_SLOTS|FREE_PACK")
# The per-site exceptions this rule replaced (2026-12-02), and the owner's own room names.
RETIRED = frozenset({
    "reserve_swap_slot", "note_reserve_swap", "depth_gap_reserve_use", "_RESERVE_SWAP",
    "SURVIVAL_FREE_SLOTS", "TRANSACTION_PACK_CAPACITY",
})
# (module, function) -> why its own reserve is not an equipment transaction step's.
ALLOWED = {
    ("home_cap.py", "begin"): "the cap tidy's take is sold at once (a round trip through the "
                              "pack, item_fate.relief_round_trip), no equipment swap step",
    ("home_cap.py", "batch_grows"): "the same round trip: the batch's next ware leaves at the "
                                    "next store (town_pack_budget.round_trip_fits)",
}


def _name(node) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def findings_of(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    module = path.name
    equipment = bool(EQUIPMENT_MODULES.match(module))
    found: list[str] = []
    functions: dict[int, str] = {}
    for function in ast.walk(tree):
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(function):
                functions.setdefault(id(node), function.name)

    def report(node, what):
        where = functions.get(id(node), "<module>")
        if (module, where) in ALLOWED:
            return
        found.append(f"{module}:{node.lineno} ({where}): {what}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _name(node.func) == "permits":
            if any(keyword.arg == "reserve_used" for keyword in node.keywords):
                report(node, "permits(..., reserve_used=...) outside town_pack_budget")
            elif equipment:
                report(node, "permits(...) in an equipment module "
                             "(read town_pack_budget.transaction_step_fits)")
        elif (equipment and isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub)
              and _name(node.left) == "PACK_CAPACITY"
              and any(RESERVE_NAME.search(_name(sub) or "") for sub in ast.walk(node.right))):
            report(node, "PACK_CAPACITY minus a reserve "
                         "(read town_pack_budget.transaction_capacity)")
        elif isinstance(node, (ast.Name, ast.Attribute)) and _name(node) in RETIRED:
            report(node, f"{_name(node)} (the room is town_pack_budget's one answer)")
        elif isinstance(node, ast.alias) and node.name in RETIRED:
            found.append(f"{module}: imports {node.name}")
    return found


def main() -> int:
    findings = []
    for path in sorted(POLICY_ROOT.glob("*.py")):
        if path.name != OWNER:
            findings.extend(findings_of(path))
    for finding in findings:
        print(f"{LABEL}: {finding}")
    print(f"{LABEL}: {len(findings)} finding(s); allowed sites {len(ALLOWED)}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
