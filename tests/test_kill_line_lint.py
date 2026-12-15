"""scripts/kill_line_lint.py: kill lines are spelled in game_messages only (n1-a life-550,
2026-12-16).  The repository passes; a kill phrase literal elsewhere fails; a docstring passes."""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import kill_line_lint as lint  # noqa: E402


def _findings(source):
    with TemporaryDirectory() as directory:
        Path(directory, "reader.py").write_text(source, encoding="utf-8")
        return lint.findings(Path(directory))


class KillLineLintTest(unittest.TestCase):
    def test_repository_passes(self):
        self.assertEqual(lint.findings(), [])

    def test_own_list_fails(self):
        # The melee_effect list of main (d3e6e52cd4) and the FIXED_TARGET_DEFEAT_VERBS row.
        self.assertEqual(len(_findings('KILLED = r"(?:を倒した。|を殺した。|は死んだ。)"\n')), 1)
        self.assertEqual(len(_findings('VERBS = ("を倒した", "を殺した", "を破壊した")\n')), 2)
        self.assertEqual(len(_findings('def f(m):\n    return m.endswith(" dies.")\n')), 1)

    def test_docstring_passes(self):
        self.assertEqual(_findings('"""Reads 「…を葬り去った。」 by game_messages."""\n'), [])


if __name__ == "__main__":
    unittest.main()
