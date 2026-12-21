"""town-search-repeat-1221: the loadout memory keys three inputs as the search reads them.

n1-b life-465 (2026-12-21 14:30-15:30, loadout-report.jsonl): 45 town searches, 7 from memory,
38 inline (474 s), 24 of the 38 returning the answer of the search before them.  The key
(warrior_optimization ``_search_memory_key``) held three inputs wider than the search reads:

- the identification-exempt ids: read only to form ``optimize_loadout``'s ``incomplete``
  (equipment_optimizer ``identification_incomplete_ids``), so an exempt piece that is evaluable
  anyway (the recorded (祝福)グレイブ) cannot change the answer;
- the destination's and gate's floors: read only as their bands (``floor_band``, the descent's
  ``floor_bands``), so floors 22 and 23 (both band 25) answer alike;
- the Magic-Eater's attack uses: read only by ``sustained_share`` (``min(1.0, uses / 50)``), so
  60 and 80 uses answer alike.

Each test runs the recorded dual-wield board (scripts/inspect_dualwield_recorded.py) through the
real entry (``prepare_warrior_optimization``): the irrelevant difference gives the same key and
the same full answer; a relevant one gives another key.

Hand-given values (not from a record): the floors 22, 23 and 26; the Magic-Eater inputs of the
last test (level 25, INT 18, the first attack power of ``me_device_attacks.POWERS``, 30/60/80
uses), patched into the recorded warrior board because the record has no Magic-Eater.
"""

import tests  # noqa: F401 -- isolate runtime paths

import unittest
from unittest.mock import patch

from hengbot import loadout_memory, me_device_attacks
from hengbot.me_loadout_offense import MagicEaterOffenseInputs
from test_background_loadout_search_1220 import RecordedBoard, _same_answer


def _key(**extra):
    """The memory key of the recorded board with ``extra`` (the search itself not run)."""
    memory = loadout_memory.SearchMemory(None)
    with patch("hengbot.warrior_optimization.optimize_loadout",
               side_effect=RuntimeError("key only")), \
            patch("hengbot.warrior_optimization.optimize_single_slot_closure",
                  side_effect=RuntimeError("key only")), \
            patch("hengbot.warrior_optimization.finale_seed_loadouts",
                  side_effect=RuntimeError("key only")):
        try:
            RecordedBoard.prepare(memory, **extra)
        except RuntimeError:
            pass
    return memory.key


def _magic_eater(uses):
    power = next(iter(me_device_attacks.POWERS))
    inputs = MagicEaterOffenseInputs(level=25, natural_int=18, powers=(power,), attack_uses=uses)
    return patch("hengbot.warrior_optimization.magic_eater_offense_inputs",
                 return_value=inputs)


class SearchKeyAsReadTest(unittest.TestCase):
    def test_exempting_an_evaluable_piece_is_the_same_key_and_answer(self):
        evaluable = next(item.id for item in RecordedBoard.items
                         if item.identification_incomplete and item.evaluable)
        held = next(item.id for item in RecordedBoard.items
                    if item.identification_incomplete and not item.evaluable)
        exempt = {"identification_exempt_item_ids": frozenset({evaluable})}
        self.assertEqual(_key(**exempt), _key())
        _same_answer(self, RecordedBoard.prepare(None, **exempt), RecordedBoard.prepare(None))
        self.assertNotEqual(
            _key(identification_exempt_item_ids=frozenset({held})), _key())

    def test_floors_of_one_band_are_the_same_key_and_answer(self):
        self.assertEqual(_key(destination_floor=22), _key(destination_floor=23))
        _same_answer(self, RecordedBoard.prepare(None, destination_floor=22),
                     RecordedBoard.prepare(None, destination_floor=23))
        self.assertNotEqual(_key(destination_floor=22), _key(destination_floor=26))
        self.assertEqual(_key(gate_floor=82), _key(gate_floor=85))
        self.assertNotEqual(_key(gate_floor=82), _key(gate_floor=91))

    def test_attack_uses_past_the_sustained_count_are_the_same_key_and_answer(self):
        with _magic_eater(60):
            key_60, answer_60 = _key(), RecordedBoard.prepare(None)
        with _magic_eater(80):
            key_80, answer_80 = _key(), RecordedBoard.prepare(None)
        with _magic_eater(30):
            key_30 = _key()
        self.assertEqual(key_60, key_80)
        _same_answer(self, answer_60, answer_80)
        self.assertNotEqual(key_30, key_60)


if __name__ == "__main__":
    unittest.main()
