"""magic_command_lint: a producer of an ``m`` / ``U`` key that consults no NO_MAGIC gate fails
(n1-e life-004, 2026-12-08, the Anti-magic cave)."""
import tests  # noqa: F401 -- isolate live runtime files

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import magic_command_lint  # noqa: E402

SEAM_MODULE = '''
def refused_here(snapshot):
    return snapshot.magic_refused_here
'''
GATE_MODULE = '''
from hengbot import magic_absorption

def power_command_refused(snapshot):
    return magic_absorption.refused_here(snapshot)
'''
COMPOSER_MODULE = '''
RACIAL_KEY = "U"

def racial_key(kind, sval):
    return RACIAL_KEY + kind + sval

def gated_producer(policy, snapshot):
    if gates.power_command_refused(snapshot):
        return None
    return racial_key("C", "g")
'''


def modules(producer: str, *, composer=COMPOSER_MODULE):
    sources = {"magic_absorption": SEAM_MODULE, "gates": GATE_MODULE,
               "powers": "from hengbot import gates\n" + composer, "producer": producer}
    return {name: magic_command_lint.Module(name, source) for name, source in sources.items()}


class MagicCommandLintTest(unittest.TestCase):
    def test_the_repository_passes(self):
        self.assertEqual(magic_command_lint.main(), 0)

    def test_an_ungated_producer_fails(self):
        found = magic_command_lint.findings(modules('''
from hengbot import powers

def new_detection(policy, snapshot):
    return powers.racial_key("C", "g")
'''), {("powers", "racial_key")}, set())
        self.assertEqual(len(found), 1)
        self.assertIn("new_detection posts powers.racial_key and consults no NO_MAGIC gate",
                      found[0])

    def test_a_producer_reaching_the_seam_through_its_helpers_passes(self):
        found = magic_command_lint.findings(modules('''
from hengbot import gates, powers

def _ready(snapshot):
    return not gates.power_command_refused(snapshot)

def new_detection(policy, snapshot):
    return powers.racial_key("C", "g") if _ready(snapshot) else None
'''), {("powers", "racial_key")}, set())
        self.assertEqual(found, [])

    def test_an_unlisted_composer_that_decides_nothing_fails(self):
        found = magic_command_lint.findings(modules("", composer='''
def cast(letter):
    return "m" + "A" + letter
'''), set(), set())
        self.assertEqual(len(found), 1)
        self.assertIn("cast composes a magic command key", found[0])

    def test_a_stale_composer_listing_fails(self):
        found = magic_command_lint.findings(modules(""), {("powers", "racial_key"),
                                                          ("powers", "gone")}, set())
        self.assertEqual(len(found), 1)
        self.assertIn("gone is listed in magic_absorption.COMPOSERS but composes", found[0])

    def test_the_static_exclusion_is_asked_only_through_the_class_aware_question(self):
        found = magic_command_lint.findings(modules('''
from hengbot.dungeon_knowledge import exploration_destination_allowed

def pick(policy, snapshot, did):
    return exploration_destination_allowed(did)
'''), {("powers", "racial_key")}, set())
        self.assertEqual(len(found), 1)
        self.assertIn("asks the static exploration_destination_allowed", found[0])


if __name__ == "__main__":
    unittest.main()
