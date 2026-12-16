"""scripts/message_line_lint.py: a board's message lines are read exactly through game_messages only
(n1-a life-550, 2026-12-16: 「燃えるような閃光が発生した！ <x2>」 was not ``in FLASH``).  The
repository passes; the readers of main fail; substring reads, docstrings and stripped lines pass."""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import message_line_lint as lint  # noqa: E402


def _findings(source):
    with TemporaryDirectory() as directory:
        Path(directory, "reader.py").write_text(source, encoding="utf-8")
        return lint.findings(Path(directory))


class MessageLineLintTest(unittest.TestCase):
    def test_repository_passes(self):
        self.assertEqual(lint.findings(), [])

    def test_exact_reads_of_main_fail(self):
        # destruction_use.observe, heal_offset, ranged_progress and status_cure of main (16b144fcbe).
        self.assertEqual(len(_findings(
            "def f(snapshot):\n    return any(message in FLASH for message in snapshot.messages)\n")), 1)
        self.assertEqual(len(_findings(
            "def f(snapshot):\n    return any(m.endswith(HEAL) for m in snapshot.messages)\n")), 1)
        self.assertEqual(len(_findings(
            "def f(snapshot):\n    return any(m.endswith(HIT) for m in getattr(snapshot, 'messages', ()))\n")), 1)
        self.assertEqual(len(_findings(
            "def f(messages):\n    for message in messages:\n        if message == BLINDED:\n"
            "            return True\n")), 1)
        # A local repeat-mark parser (tunnel_feasibility, lamp_fuel of main).
        self.assertEqual(len(_findings('def f(m):\n    return m.split(" <x", 1)[0]\n')), 1)
        self.assertEqual(len(_findings('import re\nR = re.compile(r" <x([1-9]\\d*)>$")\n')), 1)

    def test_stripped_and_substring_reads_pass(self):
        self.assertEqual(_findings(
            "from hengbot import game_messages\n"
            "def f(snapshot):\n"
            "    return (game_messages.shows(snapshot.messages, FLASH)\n"
            "            or any(game_messages.line_text(m) in FLASH for m in snapshot.messages)\n"
            "            or any('閃光' in m for m in snapshot.messages)\n"
            "            or any(m.startswith('何か') for m in snapshot.messages))\n"), [])
        self.assertEqual(_findings('"""Reads 「… <x2>」 by game_messages."""\n'), [])


if __name__ == "__main__":
    unittest.main()
