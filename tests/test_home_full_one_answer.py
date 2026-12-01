"""The Home-full question has one answer that knows stacking and the one shared Home (2026-12-01).

* ``_home_capacity_observation`` (the last Home page's stock and capacity) is read only through
  policy_home ``_home_capacity_fact``: every town reads the one Home (store/cmd-store.cpp:43,52),
  so no reader may match the town the page was seen in (n1-a life-546 2026-12-01 17:37, the boot
  swap in the next town of the tour).
* The full-Home relief is given its deposits only by ``_home_full_relief_begins`` /
  ``_begin_home_full_relief``, and the deposits it begins on pass home_cap
  ``deposit_needs_entry`` (a deposit that joins a Home stack is accepted by a full Home,
  store/store.cpp:111-149).
"""
import tests  # noqa: F401

import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"


def functions(tree):
    stack = [(tree, "")]
    while stack:
        node, prefix = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield prefix + child.name, child
                stack.append((child, prefix + child.name + "."))
            elif isinstance(child, ast.ClassDef):
                stack.append((child, prefix + child.name + "."))
            else:
                stack.append((child, prefix))


class HomeFullOneAnswerTest(unittest.TestCase):
    def setUp(self):
        self.trees = {path.stem: ast.parse(path.read_text(encoding="utf-8"))
                      for path in SRC.glob("*.py")}

    def test_the_capacity_fact_is_read_in_one_place(self):
        readers = set()
        for module, tree in self.trees.items():
            for name, function in functions(tree):
                for node in ast.walk(function):
                    if (isinstance(node, ast.Attribute) and node.attr == "_home_capacity_observation"
                            and isinstance(node.ctx, ast.Load)):
                        readers.add(f"{module}:{name}")
                    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                            and node.func.id == "getattr" and len(node.args) > 1
                            and isinstance(node.args[1], ast.Constant)
                            and node.args[1].value == "_home_capacity_observation"):
                        readers.add(f"{module}:{name}")
        # The overweight sale only asks whether a page was seen this visit; choose_key's restore
        # defaults the attribute on old checkpoints.
        self.assertEqual(readers - {"policy_home:HomeMixin._home_capacity_fact",
                                    "policy_home:HomeMixin._overweight_surplus_sale_key",
                                    "policy:HengbotPolicy.choose_key"}, set(), readers)

    def test_relief_deposits_pass_the_stacking_answer(self):
        tree = self.trees["policy_home"]
        builders = set()
        for module, tree_ in self.trees.items():
            for name, function in functions(tree_):
                for node in ast.walk(function):
                    if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "HomeFullRelief"
                            and any(keyword.arg == "deposits" for keyword in node.keywords)):
                        builders.add(f"{module}:{name}")
        self.assertEqual(builders, {"policy_home:HomeMixin._begin_home_full_relief"})
        begins = dict(functions(tree))["HomeMixin._home_full_relief_begins"]
        asked = [node for node in ast.walk(begins) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute) and node.func.attr == "deposit_needs_entry"]
        self.assertTrue(asked, "the relief's deposits must pass home_cap.deposit_needs_entry")


if __name__ == "__main__":
    unittest.main()
