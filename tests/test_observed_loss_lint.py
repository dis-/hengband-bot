"""observed_loss_lint: an observed loss repeated and compared with the HP outside the threat
modules fails unless BASELINE lists it, and a gated site fails without
threat_tiers.visible_loss_missed (n1-b life-426, Angband 44F, 2026-12-02)."""

import tests  # noqa: F401
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import observed_loss_lint


GATED = ("from hengbot import threat_tiers\n"
         "def ladder(self, snapshot, hostiles, player):\n"
         "    lethal = (threat_tiers.visible_loss_missed(self, snapshot, hostiles)\n"
         "              and self._last_damage_amount * 3 >= player.hp)\n"
         "    return lethal\n")
UNGATED = ("def ladder(self, snapshot, hostiles, player):\n"
           "    lethal = self._last_damage_amount * 3 >= player.hp\n"
           "    return lethal\n")
KEY = "base.py:ladder: self._last_damage_amount * 3 >= player.hp"


def _findings(modules: dict, baseline):
    with TemporaryDirectory() as raw:
        root = Path(raw)
        for name, source in modules.items():
            (root / f"{name}.py").write_text(source, encoding="utf-8")
        return observed_loss_lint.findings(root, baseline)


class ObservedLossLintTest(unittest.TestCase):
    def test_the_source_matches_the_baseline(self):
        self.assertEqual(observed_loss_lint.findings(), ([], []))

    def test_the_gated_baselined_site_passes(self):
        self.assertEqual(_findings({"base": GATED}, {KEY: (1, True, "why")}), ([], []))

    def test_a_gated_site_without_the_gate_fails(self):
        new, stale = _findings({"base": UNGATED}, {KEY: (1, True, "why")})
        self.assertEqual(stale, [])
        self.assertEqual(len(new), 1)
        self.assertIn("visible_loss_missed", new[0])

    def test_a_new_site_of_any_shape_fails(self):
        source = ("def a(policy, player):\n    return policy._last_damage_amount * 2 > player.hp\n"
                  "def b(loss, hp):\n    return hp <= 3 * loss\n"
                  "def c(self, observed_loss, snapshot):\n"
                  "    return observed_loss * 4 >= snapshot.player.hp\n")
        new, stale = _findings({"other": source}, {})
        self.assertEqual(stale, [])
        self.assertEqual([line.split(" compares")[0] for line in new],
                         ["other.py:2", "other.py:4", "other.py:6"])

    def test_the_threat_modules_are_not_read_and_a_gone_entry_is_stale(self):
        new, stale = _findings({"threat_tiers": UNGATED, "base": "x = 1\n"}, {KEY: (1, True, "why")})
        self.assertEqual(new, [])
        self.assertEqual(len(stale), 1)


if __name__ == "__main__":
    unittest.main()
