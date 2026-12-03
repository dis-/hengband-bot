"""scripts/identification_take_lint.py: every Home identification take is filed by its one owner."""

import tests  # noqa: F401

import unittest

import identification_take_lint as lint


class IdentificationTakeLintTest(unittest.TestCase):
    def test_repository_is_clean(self):
        self.assertEqual(lint.analyze_repository(), [])

    def test_a_take_built_elsewhere_is_found(self):
        # The shape of the 2026-12-03 binder: its own request, no weight question.
        planted = (
            "def _bind(self, snapshot, signature):\n"
            "    self._file_home_errand(snapshot, HomeErrandRequest(\n"
            "        signature, 1, 'home-catalog', 'identification-catalog'))\n"
        )
        self.assertEqual(len(lint.analyze_source("policy_home.py", planted)), 1)
        planted = planted.replace("'identification-catalog'",
                                  "home_identification.CATALOGUE_PURPOSE")
        self.assertEqual(len(lint.analyze_source("me_powerful_activation.py", planted)), 1)

    def test_the_owner_must_ask_the_admission(self):
        source = (lint.POLICY_ROOT / lint.OWNER).read_text(encoding="utf-8")
        self.assertEqual(lint.analyze_source(lint.OWNER, source), [])
        stripped = source.replace("    if not admitted(policy, board, item):\n        return False\n", "")
        self.assertNotEqual(stripped, source)
        self.assertEqual(len(lint.analyze_source(lint.OWNER, stripped)), 1)


if __name__ == "__main__":
    unittest.main()
