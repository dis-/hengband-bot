"""The start-up path that points the policy at the life's files runs (cli ``_configure_policy_output_paths``).

2026-12-26 (build of 52bee6b9ce): the function named ``best_case_gear.FILE`` and cli.py did not
import the module, so every bot ended at start-up with a NameError.  tests/test_cli.py calls the
function too, but the landing gate runs no test module older than its age limit.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from hengbot import best_case_gear, cli


class PolicyOutputPathsTest(unittest.TestCase):
    def test_every_path_is_configured(self):
        args = cli._build_argument_parser().parse_args(
            ["--state-file", "state.jsonl", "--decision-log", "life/bot-decisions.jsonl"])
        policy = SimpleNamespace(_home_entry_capture=None, _latch_capture_path=None)
        with mock.patch.object(cli.life_records, "restore") as restored:
            cli._configure_policy_output_paths(policy, args)
        restored.assert_called_once_with(policy)
        self.assertEqual(policy._best_case_gear_path, Path("life") / best_case_gear.FILE)
        # The character dump is the game's own file (--character-dump-file), not one of the life's.
        outside = {name: path for name, path in vars(policy).items()
                   if isinstance(path, Path) and path.parent != Path("life")
                   and name != "_character_dump_path"}
        self.assertEqual(outside, {})


if __name__ == "__main__":
    unittest.main()
