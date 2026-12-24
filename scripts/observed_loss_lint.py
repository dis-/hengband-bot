"""An observed HP loss multiplied and compared with the HP outside the threat modules.

n1-b life-426 (Angband 44F, 2026-12-02 07:48:07): the emergency ladder's ``observed_loss_lethal``
("one observed move that would kill us in three repeats", 2026-10-03) read one mana bolt of 113
from a ダークエルフ・ワーロック in view as lethal at HP 290 (113 x 3 >= 290), although the
projection of the monsters in view over three turns was 136 and the tiers read T3; the random
Teleportation it read landed among unknown dragons and the character died.  The observed loss is
the correction for damage the projection does not see; a loss the projection of the monsters in
view explains is already in the 3-turn test and the 即死 test.  "Did the projection miss the
loss" has one answer, ``threat_tiers.visible_loss_missed`` (the comparison
``threat_tiers.loss_beyond_projection``, which the tiers' re-reading ``_projection_missed`` reads
too).

Findings, in the modules of src/hengbot other than the threat modules (``OWNERS``):

- a comparison (``>=``, ``>``, ``<=``, ``<``) of a product one factor of which is an observed loss
  (``_last_damage_amount`` or a name with ``loss`` in it) with an HP (``.hp`` or ``hp``) that is not
  in ``BASELINE``: a new "the observed loss repeated kills" test is a second answer to the
  question; read ``threat_tiers.visible_loss_missed`` (or add the site with why);
- a baselined site marked ``gated`` whose statement does not call ``visible_loss_missed``: the
  test was turned back into the ungated x3 that killed life-426.

A key never holds a line number: ``<module>.py:<function>: <comparison>``.

    python scripts/observed_loss_lint.py           # exit 1 on a finding
    python scripts/observed_loss_lint.py --print   # every site's key
"""

from __future__ import annotations

import ast
from collections import Counter
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
OWNERS = frozenset({"threat_tiers", "threat_projection", "threat_tier_memory", "instant_death"})
GATE = "visible_loss_missed"

# key -> (count, gated, why)
BASELINE = {
    "policy_combat.py:CombatMixin._emergency_item: self._last_damage_amount * 3 >= player.hp": (
        1, True, "observed_loss_lethal (2026-10-03): an unseen caster's hit, or a hit the "
                 "projection of the hostiles in view did not explain (visible_loss_missed, "
                 "n1-b life-426)"),
    "policy_combat.py:CombatMixin._emergency_item: carried_loss * 3 >= player.hp": (
        1, False, "the lethal escape a blindness/confusion cure pre-empted (2026-10-03): the loss "
                  "carried is the one that latched the escape on the board before the cure, "
                  "already judged there"),
    "ongoing_damage.py:lethal: snapshot.player.hp <= LETHAL_LOSSES * _episode(policy, snapshot)[3]": (
        1, False, "the loss that goes on across boards (2026-12-05, n1-b life-429 on the deep lava): "
                  "only after a rest it broke, any source (terrain, poison, an attacker), or while the "
                  "player stands on ground that hurts (2026-12-24, n1-d life-020: no rest was sent); it "
                  "drinks the heal before a standstill and never starts an escape"),
}

_COMPARE = (ast.GtE, ast.Gt, ast.LtE, ast.Lt)


def _name(node) -> str | None:
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return None


def _is_loss(node) -> bool:
    name = _name(node)
    return name is not None and (name == "_last_damage_amount" or "loss" in name.lower())


def _is_loss_product(node) -> bool:
    return (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult)
            and (_is_loss(node.left) or _is_loss(node.right)))


def _is_hp(node) -> bool:
    return _name(node) == "hp"


def _calls_gate(node) -> bool:
    return any(isinstance(child, ast.Call) and _name(child.func) == GATE
               for child in ast.walk(node))


class _Sites(ast.NodeVisitor):
    def __init__(self, module: str) -> None:
        self.module = module
        self.stack: list[str] = []
        self.statements: list[ast.stmt] = []
        self.sites: list[tuple[str, int, bool]] = []   # (key, line, gate called in the statement)

    def _scope(self, node) -> None:
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _scope

    def generic_visit(self, node) -> None:
        if isinstance(node, ast.stmt) and not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            self.statements.append(node)
            super().generic_visit(node)
            self.statements.pop()
            return
        super().generic_visit(node)

    def visit_Compare(self, node) -> None:
        operands = [node.left, *node.comparators]
        for index, op in enumerate(node.ops):
            left, right = operands[index], operands[index + 1]
            if not isinstance(op, _COMPARE):
                continue
            if (_is_loss_product(left) and _is_hp(right)) or (_is_loss_product(right) and _is_hp(left)):
                comparison = ast.Compare(left=left, ops=[op], comparators=[right])
                function = ".".join(self.stack) or "<module>"
                statement = self.statements[-1] if self.statements else node
                self.sites.append((f"{self.module}.py:{function}: {ast.unparse(comparison)}",
                                   node.lineno, _calls_gate(statement)))
        self.generic_visit(node)


def sites(root: Path = POLICY_ROOT) -> list[tuple[str, int, bool]]:
    """(key, line, gated) of every observed-loss-against-HP comparison outside the threat modules."""
    found = []
    for path in sorted(root.glob("*.py")):
        if path.stem in OWNERS:
            continue
        visitor = _Sites(path.stem)
        visitor.visit(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        found += visitor.sites
    return found


def findings(root: Path = POLICY_ROOT, baseline: dict | None = None) -> tuple[list[str], list[str]]:
    """(new, stale): sites beyond ``BASELINE`` or missing their gate, and baseline keys gone."""
    baseline = BASELINE if baseline is None else baseline
    remaining = Counter({key: count for key, (count, _gated, _why) in baseline.items()})
    new = []
    for key, line, gated in sites(root):
        module = key.split(":", 1)[0]
        if remaining[key] <= 0:
            new.append(f"{module}:{line} compares an observed loss repeated with the HP "
                       f"({key.split(': ', 1)[1]}): read threat_tiers.{GATE} for a loss the "
                       f"projection did not explain, or add {key!r} to "
                       f"observed_loss_lint.BASELINE with why")
            continue
        remaining[key] -= 1
        if baseline[key][1] and not gated:
            new.append(f"{module}:{line} the observed-loss test ({key.split(': ', 1)[1]}) no longer "
                       f"calls threat_tiers.{GATE} in its statement: a loss the projection of the "
                       f"hostiles in view explains is not lethal (n1-b life-426)")
    stale = sorted(f"BASELINE entry no longer found ({count} left): {key}"
                   for key, count in remaining.items() if count > 0)
    return new, stale


def main(argv: list[str]) -> int:
    if "--print" in argv:
        for key, line, gated in sites():
            print(f"{line:6d} {'gated  ' if gated else 'ungated'} {key}")
        return 0
    new, stale = findings()
    for line in new + stale:
        print(line)
    print(f"observed_loss_lint: {len(new)} finding(s), {len(stale)} stale baseline entr(ies)")
    return 1 if new or stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
