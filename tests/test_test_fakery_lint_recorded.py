"""test_fakery_lint ``recorded-mutated`` (2026-12-15, gate-align-1215).

A ``tests/*_recorded.py`` test proves a fix on the captured board unmodified (MAINTAINABILITY.md 11 (b)).
A function there that edits the board carries ``# TEST_FAKERY_LINT_ALLOW: recorded-mutated: <why>``.
These cases parse source strings only; no test tree is scanned.
"""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from test_fakery_lint import analyze_recorded_mutations, analyze_source  # noqa: E402


class TestRecordedMutated(unittest.TestCase):
    def rules(self, source):
        return [(finding.rule, finding.test, bool(finding.allowed_reason))
                for finding in analyze_recorded_mutations(source)]

    def test_each_mutation_shape_is_found(self):
        source = '''
from dataclasses import replace
import dataclasses

def test_replace(board):
    return replace(board, turn=2)

def test_module_replace(board):
    return dataclasses.replace(board, turn=2)

def test_dict(raw):
    raw["equipment"] = []

def test_item():
    return StoreItem(letter="a", name="x", count=1)

def test_attribute(self):
    self.raw["turn"] += 1
'''
        self.assertEqual(self.rules(source), [
            ("recorded-mutated", "test_replace", False),
            ("recorded-mutated", "test_module_replace", False),
            ("recorded-mutated", "test_dict", False),
            ("recorded-mutated", "test_item", False),
            ("recorded-mutated", "test_attribute", False),
        ])

    def test_reads_and_string_replace_are_not_mutations(self):
        source = '''
def test_reads(board, raw, rows):
    rows[0] = board.turn
    return raw["name"].replace("a", "b")
'''
        self.assertEqual(self.rules(source), [])

    def test_a_declaration_in_or_above_the_function_labels_it(self):
        source = '''
# TEST_FAKERY_LINT_ALLOW: recorded-mutated: constructed extra case, the shovel moved to the pack
def test_constructed(board):
    return replace(board, turn=2)

def test_inside(board):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: constructed extra case
    return replace(board, turn=2)
'''
        self.assertEqual(self.rules(source), [
            ("recorded-mutated", "test_constructed", True),
            ("recorded-mutated", "test_inside", True),
        ])

    def test_an_unused_declaration_is_stale(self):
        source = '''
def test_reads(board):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: nothing here
    return board.turn
'''
        self.assertEqual(self.rules(source), [("stale-allowance", "<marker>", False)])

    def test_the_other_rules_do_not_call_the_marker_stale(self):
        source = '''
def test_inside(board):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: constructed extra case
    return replace(board, turn=2)
'''
        self.assertEqual(analyze_source(source), [])


if __name__ == "__main__":
    unittest.main()
