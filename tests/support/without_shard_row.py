"""DECLARED CONSTRUCTED for recorded fixtures older than the depth table's shard row (2026-11-28,
policy_constants SHARD_RESIST_DEPTH): the table without that row in every module holding it, so
a test whose question is another row (the speed rows, the speed-ring keep) reads the gates the
record was decided under.  Its characters had no shard resistance and, under the row, the bands
from SHARD_RESIST_DEPTH hold them for a reason the test does not ask about."""
import sys
from unittest import mock

from hengbot import policy_constants


def patches():
    table = policy_constants.DEPTH_ABILITY_REQUIREMENTS
    without = tuple((first, adds) for first, adds in table if "resist_shard" not in adds)
    return [mock.patch.object(module, "DEPTH_ABILITY_REQUIREMENTS", without)
            for name, module in list(sys.modules.items())
            if name.startswith("hengbot") and getattr(module, "DEPTH_ABILITY_REQUIREMENTS", None) is table]
