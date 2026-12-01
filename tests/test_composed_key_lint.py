"""composed_key_lint: a direction or target walk appended to a command key outside the input
entry fails unless observed_input lists its composer (review 2026-11-23 K4, (a)-3)."""

import tests  # noqa: F401
import unittest

import composed_key_lint


SUFFIX = ("def shoot(policy, snapshot, item, direction):\n"
          "    return reserved_item_command(policy, snapshot, 'wand', item, suffix=direction)\n")
TARGET = ("def aim(policy, snapshot, ammo):\n"
          "    return reserved_item_command(policy, snapshot, 'fire', ammo, suffix='*t5\\x1b')\n")
APPEND = ("TUNNEL_KEY = 'T'\n"
          "def dig(policy, direction):\n"
          "    return TUNNEL_KEY + direction\n")
WALK = ("def walk(policy, here, there):\n"
        "    return '*p' + policy._cursor_delta_keys(here, there) + 't5\\x1b'\n")


def _findings(modules, suffix=None, append=None):
    return composed_key_lint.findings(modules, suffix or {}, append or {})


class ComposedKeyLintTest(unittest.TestCase):
    def test_the_tree_is_clean(self):
        self.assertEqual(composed_key_lint.main(), 0)

    def test_unlisted_suffix_call_fails_and_listed_passes(self):
        self.assertEqual(len(_findings({"m": SUFFIX})), 1)
        self.assertEqual(_findings({"m": SUFFIX}, {("m", "shoot"): (1, frozenset({"direction"}))}),
                         [])

    def test_a_count_that_differs_or_a_stale_row_fails(self):
        self.assertEqual(len(_findings({"m": SUFFIX},
                                       {("m", "shoot"): (2, frozenset({"direction"}))})), 1)
        self.assertEqual(len(_findings({}, {("m", "gone"): (1, frozenset({"direction"}))})), 1)

    def test_unknown_suffix_kind_fails(self):
        self.assertEqual(len(_findings({"m": SUFFIX}, {("m", "shoot"): (1, frozenset({"move"}))})),
                         1)

    def test_target_literal_needs_a_listed_composer(self):
        unlisted = _findings({"m": TARGET})
        self.assertTrue(any("target-mode literal" in line for line in unlisted))
        self.assertEqual(
            _findings({"m": TARGET}, {("m", "aim"): (1, frozenset({"target-cursor"}))}), [])

    def test_appended_direction_and_target_walk_need_a_row(self):
        self.assertEqual(len(_findings({"m": APPEND})), 1)
        self.assertEqual(_findings({"m": APPEND}, append={("m", "dig"): (1, "passthrough")}), [])
        walk = _findings({"m": WALK})
        self.assertEqual(len(walk), 3)   # the append, '*p' and the 't5\x1b' literal
        self.assertEqual(_findings({"m": WALK}, append={("m", "walk"): (1, "passthrough")}), [])

    def test_an_aimed_suffix_sent_with_the_command_fails(self):
        """Owner answer (b)-5: the wand/rod/fire/throw suffix waits for its observed question."""
        whole = composed_key_lint.gate_findings(lambda key, *_a: (key, []), "a", (None,))
        self.assertEqual(len(whole), 3)          # the direction and both target walks
        from hengbot.input_executor import ScreenKind
        from hengbot.observed_input import AIMED_ITEM_COMMANDS, compile_observed_input
        self.assertEqual(composed_key_lint.gate_findings(
            compile_observed_input, AIMED_ITEM_COMMANDS, (ScreenKind.COMMAND, None)), [])

    def test_a_raw_travel_symbol_index_fails_outside_its_reader(self):
        # n1-a life-546 2026-12-01 14:33:51: TOWN_TRAVEL_STORE_SYMBOLS[8] raised IndexError.
        raw = ("def approach(policy, store_type):\n"
               "    return '`n' + TOWN_TRAVEL_STORE_SYMBOLS[store_type] + '.'\n")
        attribute = ("def approach(policy, store_type):\n"
                     "    return policy_constants.TOWN_TRAVEL_STORE_SYMBOLS[store_type]\n")
        self.assertEqual(len(composed_key_lint.travel_symbol_findings({"policy_shop": raw})), 1)
        self.assertEqual(len(composed_key_lint.travel_symbol_findings({"m": attribute})), 1)
        reader = ("def town_travel_store_symbol(store_type):\n"
                  "    return TOWN_TRAVEL_STORE_SYMBOLS[store_type]\n")
        self.assertEqual(composed_key_lint.travel_symbol_findings({"policy_constants": reader}),
                         [])
        # The same function name in another module is not the reader.
        self.assertEqual(len(composed_key_lint.travel_symbol_findings({"policy_town": reader})), 1)

    def test_the_tree_has_no_raw_travel_symbol_index(self):
        sources = {path.stem: path.read_text(encoding="utf-8")
                   for path in sorted(composed_key_lint.POLICY_ROOT.glob("*.py"))}
        self.assertEqual(composed_key_lint.travel_symbol_findings(sources), [])

    def test_the_input_entry_is_exempt(self):
        self.assertEqual(_findings({"observed_input": SUFFIX + APPEND + TARGET}), [])


if __name__ == "__main__":
    unittest.main()
