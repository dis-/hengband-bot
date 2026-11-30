"""scripts/deep_t1_mover_lint.py: a new mover that walks for a known T1, a fetch or the stairs
without asking the one verdict fails; the current tree passes."""
import tests  # noqa: F401 -- isolate live runtime files

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "deep_t1_mover_lint.py"
SPEC = importlib.util.spec_from_file_location("deep_t1_mover_lint", SCRIPT)
lint = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lint)

NEW_MOVER = '''
REASON = "sensed-t1:" + "approach-somewhere"


def walk(policy, snapshot, step):
    policy.last_reason = REASON
    return policy._step_toward(snapshot, step)


def asks(policy, snapshot, step):
    if not deep_t1_verdict.loot_first(policy, snapshot):
        return None
    policy.last_reason = "destruction-loot:" + "fetch"
    return policy._step_toward(snapshot, step)


def unwatched(policy, snapshot, step):
    policy.last_reason = "explore"
    return policy._step_toward(snapshot, step)
'''


class DeepT1MoverLintTest(unittest.TestCase):
    def test_the_tree_passes(self):
        self.assertEqual(lint.main(), 0)

    def test_a_new_mover_without_the_verdict_fails(self):
        with TemporaryDirectory() as directory:
            Path(directory, "new_mover.py").write_text(NEW_MOVER, encoding="utf-8")
            with mock.patch.object(lint, "SOURCE", Path(directory)):
                found = lint.movers()
        self.assertEqual(found, {"new_mover.py:walk": False, "new_mover.py:asks": True})


if __name__ == "__main__":
    unittest.main()
