#!/usr/bin/env python3
"""Every weight-caused town halt is named in ``overweight_departure`` (review 2026-11-30).

Six town stops in three days (2fd370ac32, 1a3ecaa31d, e870d5e3c9, 137f43deac, 580af1ccb6,
24091cc3af) were a route that halted for the weight without passing the weight's one answer.  The
halts are now named by ``overweight_departure.name_halt`` and raised by ``halt_or_relief``, and
``_town_blocked_key`` asks ``overweight_departure.blocked_relief`` before it names a stop.  This
rejects an assignment of a halt reason that mentions the weight anywhere else:

* the target is a halt slot (``<x>._town_blocked_reason``, ``<x>.last_reason``, a plain
  ``blocked_reason`` / ``halt_reason`` local);
* the value mentions the weight: a string containing ``weight``, a name or attribute whose
  identifier contains ``weight`` (a constant such as ``OVERWEIGHT_HOME_UNREACHABLE`` or
  ``overweight_departure.X``), or a module constant of the same file whose string does.  A
  ``last_reason`` counts only a string of a ``blocked`` reason (``home:weight-overload-deposit``
  is progress, and its condition reads ``_inventory_overweight``).

``BASELINE`` lists the sites left for a follow-up, ``<file>:<function>`` with their count; a site
that is gone is reported so the entry is removed.

Extended 2026-12-04 (n1-a life-546 12:47, the same stop at 219.9 lb of a 175.0 lb limit): (iii)
below, the shed the weight answers count is the shed the relief composes.

Extended 2026-12-01 (n1-a life-546 03:38:54, town:blocked:survival:inventory_weight_ready at
190.1 lb of a 180.0 lb limit, no speed lost): the weight is always meetable, so the relief's
ladder must be total.  Two more checks (``ladder_findings``):

(i) acquisitions ask the one weight answer.  Every town item operation key is composed by
    ``item_reservation.store_item_key`` (``ACQUISITION_COMPOSER``): a ``reserved_item_command``
    with an acquiring kind (``ACQUIRING_KINDS``) anywhere else fails, and a town module's
    ``reserved_item_command`` with a kind that is not a literal must be a registered dispatcher
    (``KIND_DISPATCHERS``, each with why it never acquires).  The composer's admissions
    (``purchase_fits``, ``home_take_fits``) and pack_weight_answer ``weight_addition_admitted`` must call the
    weight answer (``WEIGHT_ANSWERS``), every call of an admission must pass ``policy=`` (the
    weight needs the policy), and the registered planners (``ACQUISITION_PLANNERS``) must call an
    admission or the answer.
(ii) the halt is the ladder's last step.  ``_town_blocked_key`` asks
    ``overweight_departure.blocked_relief`` before it names anything; in ``blocked_relief`` every
    ``return UNANSWERED`` but the not-a-weight-halt guard sits under a refused ``give_way``; and
    the town end's weight leaf (``inventory_weight_ready`` named ``survival:``/``unmet:``) is a
    cause the chain relieves (``relief_cause``).

Extended 2026-12-15 (n1-a life-547 13:11, the relief held the Home's shovel while its take read the
raw limit): (iv) ``limit_read_findings``, the weight question is answered in one place.  A function
outside pack_weight_answer and overweight_departure that reads the weight limit or the kit
predicate (``LIMIT_READS``) must be registered in ``LIMIT_READ_SITES`` with the other question it
answers.
"""

from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
# The module that names and raises the weight halts.
CONTAINER = "overweight_departure.py"
# Attribute slots and local names a halt reason is assigned to.
SLOT_ATTRIBUTES = frozenset({"_town_blocked_reason", "last_reason"})
SLOT_NAMES = frozenset({"blocked_reason", "halt_reason"})
MARK = "weight"
# Sites left for a follow-up: "<file>:<function>" -> the number of assignments allowed there.
BASELINE: dict[str, int] = {}


def _module_strings(tree: ast.Module) -> dict[str, str]:
    """The file's module-level string constants."""
    strings = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    strings[target.id] = node.value.value
    return strings


def _mentions_weight(value: ast.AST, strings: dict[str, str], *, last_reason: bool) -> bool:
    for node in ast.walk(value):
        text = None
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        elif isinstance(node, ast.Name):
            if MARK in node.id.lower() and not last_reason:
                return True
            text = strings.get(node.id)
        elif isinstance(node, ast.Attribute) and MARK in node.attr.lower() and not last_reason:
            return True
        if text and MARK in text.lower() and (not last_reason or "blocked" in text):
            return True
    return False


def _target_slot(target: ast.AST) -> str | None:
    if isinstance(target, ast.Attribute) and target.attr in SLOT_ATTRIBUTES:
        return target.attr
    if isinstance(target, ast.Name) and target.id in SLOT_NAMES:
        return target.id
    return None


def sites(source: str, filename: str = "mutant.py") -> list[tuple[str, int]]:
    """(``<file>:<function>``, line) of every weight halt assigned outside ``CONTAINER``."""
    if filename == CONTAINER:
        return []
    tree = ast.parse(source)
    strings = _module_strings(tree)
    found = []

    def visit(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = function
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = child.name
            if isinstance(child, (ast.Assign, ast.AnnAssign)) and child.value is not None:
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                for target in targets:
                    slot = _target_slot(target)
                    if slot and _mentions_weight(child.value, strings,
                                                 last_reason=slot == "last_reason"):
                        found.append((f"{filename}:{function}", child.lineno))
            visit(child, name)

    visit(tree, "<module>")
    return found


def findings(root: Path = POLICY_ROOT, baseline: dict[str, int] | None = None) -> list[str]:
    baseline = BASELINE if baseline is None else baseline
    counted: dict[str, list[int]] = {}
    for path in sorted(root.rglob("*.py")):
        for site, line in sites(path.read_text(encoding="utf-8"), path.name):
            counted.setdefault(site, []).append(line)
    out = []
    for site, lines in sorted(counted.items()):
        allowed = baseline.get(site, 0)
        if len(lines) > allowed:
            out.append(f"{site}: line {lines[allowed]}: assigns a weight halt; name it with "
                       f"overweight_departure.name_halt / halt_or_relief")
    for site, allowed in sorted(baseline.items()):
        if len(counted.get(site, ())) < allowed:
            out.append(f"{site}: baseline allows {allowed}, found {len(counted.get(site, ()))}; "
                       f"shrink BASELINE")
    return out


# --- (i) acquisitions ask the one weight answer -------------------------------------------
ACQUISITION_COMPOSER = ("item_reservation.py", "store_item_key")
ACQUIRING_KINDS = frozenset({"buy", "withdraw"})
# Town modules whose item commands are checked for a non-literal kind.
TOWN_PREFIXES = ("policy_home", "policy_shop", "policy_town", "policy_supply", "policy_equipment",
                 "policy_instore", "town_", "home_", "store_", "item_reservation")
# Non-literal-kind dispatchers of a town module and why they never acquire.
KIND_DISPATCHERS = {
    "item_reservation.py:store_item_key": "the composer itself",
    "policy_home.py:_town_item_command_entry_key":
        "its callers pass inscribe/uninscribe-equipped, overweight-surplus, destroy, drop",
    "policy_home.py:_home_disposal_processing_key":
        "an identification source used on a pack slot (READ_KEY or a device)",
    "policy_town.py:_town_device_processing_key":
        "an identification source used on a pack slot (READ_KEY or a device)",
    "policy_town.py:_town_item_processing_dispatch_key":
        "a *Identify* source used on a pack slot (READ_KEY or a device)",
    "town_terminal.py:_commit_item_command":
        "replays the admitted item command for its diagnostic; its key is not posted",
}
# (file, function) -> the names one of which it must call: the weight answer itself.
WEIGHT_ANSWERS = {
    ("town_pack_budget.py", "purchase_fits"): {"weight_departs"},
    ("town_pack_budget.py", "home_take_fits"): {"take_weight_departs"},
    ("town_pack_budget.py", "take_weight_departs"): {"take_departs"},
    ("town_pack_budget.py", "weight_departs"): {"addition_departs"},
    ("pack_weight_answer.py", "weight_addition_admitted"): {"addition_departs"},
}
ADMISSIONS = frozenset({"purchase_fits", "home_take_fits"})
# The planners that queue or choose weight for the town (the purchase, the Home take, the mining
# kit's digger, the standing digger take): each asks an admission or the answer.
ANSWER_NAMES = ADMISSIONS | {"weight_addition_admitted", "_home_take_composable",
                             "_shelf_row_composable", "_home_digger_takeable", "addition_departs"}
ACQUISITION_PLANNERS = (
    ("item_reservation.py", "store_item_key"),
    ("policy_equipment.py", "_queue_standing_home_digger"),
    ("policy_home.py", "_home_digger_takeable"),
    ("policy_home.py", "_queue_home_catalogue_shortages"),
    ("policy_home.py", "_queue_home_ammo_top_up"),
    ("policy_shop.py", "_store_purchase_fits_pack"),
    ("policy_supply.py", "_shelf_row_composable"),
    ("policy_supply.py", "_home_take_composable"),
)
# (iii) the shed the answers count is the shed the relief composes (n1-a life-546 2026-12-04
# 12:47: the Home take of a second digger was admitted by shedding 15 reserved Potions of Heroism and
# the mining set's first digger, the relief's destruction refused both, and the town end stopped on
# the weight).  Every ``shed_candidates`` call passes ``composable=True`` but the registered sites;
# the predicate ``composable_quantity`` and the relief's destruction name the same sink and owner.
SHED_ANSWER = "shed_candidates"
SHED_WITHOUT_COMPOSABLE = {
    "overweight_departure.py:swap_departs":
        "an equipment swap's load before its first step (2026-11-27): the pack's retention after "
        "the swap (the overweight ammunition plan) is not this board's",
}
DISPOSAL = ("policy_home.py", "_overweight_surplus_sale_key")
DISPOSAL_COMPOSER = "_town_item_command_entry_key"
# (ii) the halt's ladder.
LADDER = ("overweight_departure.py", "blocked_relief")
HALT_RAISER = ("policy_town.py", "_town_blocked_key")


def _functions(tree: ast.AST):
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def _call_name(call: ast.Call) -> str | None:
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    return func.id if isinstance(func, ast.Name) else None


def _called(node: ast.AST) -> set[str]:
    return {name for call in ast.walk(node) if isinstance(call, ast.Call)
            for name in [_call_name(call)] if name}


def acquisition_sites(source: str, filename: str) -> list[str]:
    """(i)'s findings in one file."""
    tree = ast.parse(source)
    out = []
    town = filename.startswith(TOWN_PREFIXES)
    for function in _functions(tree):
        site = f"{filename}:{function.name}"
        for call in ast.walk(function):
            if not isinstance(call, ast.Call):
                continue
            name = _call_name(call)
            if name == "reserved_item_command" and len(call.args) >= 3:
                kind = call.args[2]
                if isinstance(kind, ast.Constant):
                    if (kind.value in ACQUIRING_KINDS
                            and (filename, function.name) != ACQUISITION_COMPOSER):
                        out.append(f"{site}: line {call.lineno}: composes a {kind.value!r} key "
                                   f"outside item_reservation.store_item_key")
                elif town and site not in KIND_DISPATCHERS:
                    out.append(f"{site}: line {call.lineno}: an item command of a non-literal "
                               f"kind; register it in KIND_DISPATCHERS with why it never acquires")
            if name in ADMISSIONS and function.name not in ADMISSIONS:
                policy = next((k.value for k in call.keywords if k.arg == "policy"), None)
                if policy is None or (isinstance(policy, ast.Constant) and policy.value is None):
                    out.append(f"{site}: line {call.lineno}: {name} without policy= skips the "
                               f"weight answer")
    return out


def _source(name: str, root: Path) -> str | None:
    path = root / name
    return path.read_text(encoding="utf-8") if path.exists() else None


def _function(root: Path, filename: str, name: str):
    source = _source(filename, root)
    if source is None:
        return None
    return next((f for f in _functions(ast.parse(source)) if f.name == name), None)


def ladder_findings(root: Path = POLICY_ROOT) -> list[str]:
    """(i) and (ii) over the bot's sources."""
    out = []
    for path in sorted(root.rglob("*.py")):
        out += acquisition_sites(path.read_text(encoding="utf-8"), path.name)
    for (filename, function_name), required in WEIGHT_ANSWERS.items():
        function = _function(root, filename, function_name)
        if function is None or not _called(function) & required:
            out.append(f"{filename}:{function_name}: must call {sorted(required)} "
                       f"(the one weight answer of an acquisition)")
    for filename, function_name in ACQUISITION_PLANNERS:
        function = _function(root, filename, function_name)
        if function is None or not _called(function) & ANSWER_NAMES:
            out.append(f"{filename}:{function_name}: an acquisition planner that asks no "
                       f"admission or weight answer")
    out += halt_findings(_function(root, *HALT_RAISER), _function(root, *LADDER))
    out += shed_findings(root)
    return out


def shed_sites(source: str, filename: str) -> list[str]:
    """(iii) in one file: a ``shed_candidates`` call without ``composable=True`` outside the
    registered sites."""
    out = []
    for function in _functions(ast.parse(source)):
        site = f"{filename}:{function.name}"
        for call in ast.walk(function):
            if not (isinstance(call, ast.Call) and _call_name(call) == SHED_ANSWER):
                continue
            flag = next((k.value for k in call.keywords if k.arg == "composable"), None)
            if (isinstance(flag, ast.Constant) and flag.value is True) or site in SHED_WITHOUT_COMPOSABLE:
                continue
            out.append(f"{site}: line {call.lineno}: {SHED_ANSWER} without composable=True counts "
                       f"a shed the relief's disposal may refuse; pass composable=True or register "
                       f"the site in SHED_WITHOUT_COMPOSABLE with why")
    return out


def shed_findings(root: Path = POLICY_ROOT) -> list[str]:
    """(iii) over the bot's sources, and the disposal's sink against the predicate's."""
    out = []
    for path in sorted(root.rglob("*.py")):
        out += shed_sites(path.read_text(encoding="utf-8"), path.name)
    for site in SHED_WITHOUT_COMPOSABLE:
        filename, _, name = site.partition(":")
        function = _function(root, filename, name)
        if function is None or SHED_ANSWER not in _called(function):
            out.append(f"{site}: registered in SHED_WITHOUT_COMPOSABLE but calls no "
                       f"{SHED_ANSWER}; remove the entry")
    import sys
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from hengbot import overweight_departure
    disposal = _function(root, *DISPOSAL)
    pairs = set()
    if disposal is not None:
        for call in ast.walk(disposal):
            if (isinstance(call, ast.Call) and _call_name(call) == DISPOSAL_COMPOSER
                    and len(call.args) >= 4
                    and all(isinstance(arg, ast.Constant) for arg in (call.args[1], call.args[3]))):
                pairs.add((call.args[3].value, call.args[1].value))
    wanted = (overweight_departure.DISPOSAL_OWNER, overweight_departure.DISPOSAL_SINK)
    if wanted not in pairs:
        out.append(f"{':'.join(DISPOSAL)}: the relief's destruction composes {sorted(pairs)}, "
                   f"not overweight_departure (DISPOSAL_OWNER, DISPOSAL_SINK) {wanted}: "
                   f"composable_quantity answers for another disposal")
    return out


def halt_findings(raiser, ladder) -> list[str]:
    """(ii): the halt raiser asks the ladder first; the ladder names a weight halt only after a
    refused give-way; the town end's weight leaf is a relieved cause."""
    out = []
    asked = False
    if raiser is not None:
        for statement in raiser.body:
            if "blocked_relief" in _called(statement):
                asked = True
                break
            if any(isinstance(node, (ast.Assign, ast.AnnAssign, ast.Return))
                   for node in ast.walk(statement)):
                # A halt named or a key returned before the ladder was asked.
                break
    if not asked:
        out.append(f"{':'.join(HALT_RAISER)}: must ask overweight_departure.blocked_relief before "
                   f"it names a halt")
    if ladder is None:
        out.append(f"{':'.join(LADDER)}: missing")
        return out
    guards = 0
    for node in ast.walk(ladder):
        if not isinstance(node, ast.If):
            continue
        named = [statement for statement in node.body
                 if isinstance(statement, ast.Return) and isinstance(statement.value, ast.Name)
                 and statement.value.id == "UNANSWERED"]
        if not named or "give_way" in _called(node.test):
            continue
        if _is_cause_guard(node.test):
            guards += 1
            continue
        out.append(f"{':'.join(LADDER)}: line {named[0].lineno}: names the halt before the "
                   f"give-way (the ladder's last step)")
    if guards != 1:
        out.append(f"{':'.join(LADDER)}: expected one not-a-weight-halt guard, found {guards}")
    import sys
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from hengbot import overweight_departure
    from hengbot.departure_leaf_classes import class_of
    leaf = overweight_departure.WEIGHT_LEAF
    if class_of(leaf) is None:
        out.append(f"overweight_departure.WEIGHT_LEAF {leaf!r} is not a departure leaf")
    for prefix in ("survival:", "unmet:"):
        if overweight_departure.relief_cause(prefix + leaf) is None:
            out.append(f"overweight_departure.relief_cause: the town end's {prefix}{leaf} is "
                       f"not relieved")
    return out


def _is_cause_guard(test: ast.AST) -> bool:
    """``cause is None or ...``: the halt is not the weight's."""
    return any(isinstance(node, ast.Compare) and isinstance(node.left, ast.Name)
               and node.left.id == "cause" and any(isinstance(op, ast.Is) for op in node.ops)
               for node in ast.walk(test))


# --- (iv) the weight question is answered in one place (review 2026-12-15) ------------------
# n1-a life-547 2026-12-15 13:11: the relief held the Home's shovel as the open set's kit while
# the take of it read the raw limit privately, and the set walked 1F without a digger.  "May this
# be added, and which kit does the weight keep" is pack_weight_answer's; the ladder's own steps are
# overweight_departure's.  Any other function that reads the weight limit or the kit predicate is
# registered below with why it asks another question; a new one fails.
LIMIT_READS = frozenset({"_inventory_weight_limit", "_weight_deposit_limit", "mining_kit_piece"})
LIMIT_ANSWER_MODULES = frozenset({"pack_weight_answer.py", CONTAINER})
LIMIT_READ_SITES = {
    "equipment_swap_weight.py:withdraw_overload":
        "an equipment swap's refusal record before its first step (swap_departs asks the ladder)",
    "home_identification.py:weight_keeps":
        "whether the relief's deposit puts an identification take back (its own line, the "
        "_inventory_overweight limit), not whether the take departs",
    "home_supply_cap.py:sale_load_fits":
        "the cap tidy's and the cash sale's round trip to the next store (no speed lost), a sale "
        "ware, not kit",
    "policy_home.py:HomeMixin._inventory_overweight":
        "the one 'is the pack over the relief's line' answer the relief and the leaf read",
    "policy_home.py:HomeMixin._weight_deposit_limit":
        "the relief's line (the finale's limit and this visit's waiver)",
    "policy_home.py:HomeMixin._overweight_surplus_sale_key":
        "how much the relief's sale must shed (the excess), not whether to add",
    "policy_home.py:HomeMixin._ammo_carry_target":
        "how many rounds the plan fits under the limit (the retention target)",
    "policy_home.py:HomeMixin._weight_relief_selection":
        "the relief's record of the excess it sheds",
    "policy_home.py:HomeMixin._overweight_home_deposit":
        "the deposit that clears the excess at once",
    "policy_supply.py:SupplyMixin._compute_supply_ledger":
        "the food target read at the speed without the overload (n1-a life-546 2026-12-12)",
    "policy_town.py:TownMixin._departure_minimum":
        "the departure leaf: no limit known is unknown, else _inventory_overweight",
    "surplus_artifact_sale.py:relief_key":
        "a diagnostic record of the load and the limit",
    "town_parted_kinds.py:parted_kind_required":
        "the kit needed now beats the visit's sold-kind ledger (a rebuy, not a weight answer)",
    "town_pack_budget.py:destruction_staff_step_admits":
        "the forced slowdown step of the *Destruction* staff (a ladder step, owner 2026-12-11)",
    "town_terminal.py:supply_load_retained":
        "a diagnostic record of the refused wares, the load and the limit",
}


def _qualified_functions(tree: ast.AST):
    """(``Class.method``, ``function`` or ``outer.inner``, node) of every function."""
    def visit(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if not isinstance(child, ast.ClassDef):
                    yield f"{prefix}{child.name}", child
                yield from visit(child, f"{prefix}{child.name}.")
            else:
                yield from visit(child, prefix)
    yield from visit(tree, "")


def _own_calls(function: ast.AST):
    """The calls of ``function``'s body outside its nested functions and classes (a lambda's
    calls are its own)."""
    stack = list(ast.iter_child_nodes(function))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.Call):
            yield node
        stack.extend(ast.iter_child_nodes(node))


def limit_read_sites(source: str, filename: str) -> list[str]:
    """``<file>:<function>`` of every function of one file outside the answer modules that calls
    a ``LIMIT_READS`` name in its own body."""
    if filename in LIMIT_ANSWER_MODULES:
        return []
    return [f"{filename}:{name}" for name, function in _qualified_functions(ast.parse(source))
            if any(_call_name(call) in LIMIT_READS for call in _own_calls(function))]


def limit_read_findings(root: Path = POLICY_ROOT, sites: dict[str, str] | None = None) -> list[str]:
    """(iv) over the bot's sources: a private read of the weight limit or the kit outside
    pack_weight_answer and overweight_departure that ``LIMIT_READ_SITES`` does not register."""
    sites = LIMIT_READ_SITES if sites is None else sites
    found = set()
    for path in sorted(root.rglob("*.py")):
        found.update(limit_read_sites(path.read_text(encoding="utf-8"), path.name))
    out = [f"{site}: reads the weight limit or the kit privately; ask "
           f"pack_weight_answer.weight_addition_admitted / weight_kit_categories, or register the "
           f"site in LIMIT_READ_SITES with the other question it answers"
           for site in sorted(found - set(sites))]
    out += [f"{site}: registered in LIMIT_READ_SITES but reads no limit; remove the entry"
            for site in sorted(set(sites) - found)]
    return out


def main() -> int:
    found = findings() + ladder_findings() + limit_read_findings()
    for finding in found:
        print(f"weight-halt-lint: {finding}")
    print(f"weight-halt-lint: {len(found)} violation(s)")
    return bool(found)


if __name__ == "__main__":
    raise SystemExit(main())
