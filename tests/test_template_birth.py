"""template_birth.read_save: the stat caps of a quick-start template read from the savefile itself (owner 2026-12-10,
n1-b's template had CON 18/80).  The save is built here with the game's own layout and XOR chain
(src/save/save-util.cpp sf_put, src/save/player-writer.cpp wr_player, src/save/info-writer.cpp save_quick_start)."""

import tests  # noqa: F401
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import template_birth as tb  # noqa: E402

# bot_mindflayer-20261207-fixed: STR 18/80 INT 18/120 WIS 18/130 DEX 18/90 CON 18/80 CHR 18/100 (raw 18 + n).
MINDFLAYER_CAPS = [98, 138, 148, 108, 98, 118]


# The first ten HP rolls of the two server templates (read with ``caps`` on 2026-12-11): player_hp[0] is the CL1 roll.
HP_20261207 = [50, 63, 74, 84, 85, 86, 95, 100, 113, 114]
HP_20261210 = [31, 35, 38, 43, 52, 62, 73, 78, 86, 98]


def game_source():
    """The game's source tree above this repository (C:\hengband), or None."""
    for parent in Path(__file__).resolve().parents:
        if (parent / tb.STAT_ADJUSTMENT_TABLES[0]).exists():
            return parent
    return None


def player_record(name, caps, own_caps=None, hp_max=423, hit_die=13, first_hp=None, race=21):
    s16 = lambda v: struct.pack('<h', v)  # noqa: E731
    out = bytearray()
    for text in (name, '(セーブ)', ''):
        out += text.encode('utf-8') + b'\0'
    out += bytes([0, race, 16, 10, 0, 0])                     # sex race class personality realm1 realm2
    out += s16(101) + s16(64) + s16(117) + s16(37) + struct.pack('<i', 236)
    out += b''.join(s16(v) for v in [17, 17, 9, 16, 17, 10])  # stat_max
    out += b''.join(s16(v) for v in caps)                     # stat_max_max
    hp = list(first_hp or []) + [hp_max * (i + 1) // 50 for i in range(len(first_hp or []), 50)]
    out += b''.join(s16(v) for v in hp)
    out += s16(0) + b''.join(s16(0) for _ in range(8))
    out += b'line\0' * 4 + b'\0' + b'\x01'                    # history, unused 0, quick_ok
    out += b'line\0' * 4
    out += bytes([race, 16, 10, 0, 0, 0, 0, hit_die]) + struct.pack('<H', 120) + s16(101) + s16(64) + s16(117)
    out += b''.join(s16(v) for v in [17, 17, 9, 16, 17, 10])
    out += b''.join(s16(v) for v in (own_caps or caps))
    return bytes(out)


def encode(values):
    out, xor = bytearray(), 0
    for value in values:
        xor ^= value
        out.append(xor)
    return bytes(out)


def save_bytes(record, decoy=b''):
    # options record region, a message naming the character (not a player record), then the record
    return encode(bytes(tb.OPTIONS_START + tb.OPTIONS_LENGTH) + decoy + b'\0' + record + bytes(64))


class ReadSaveTest(unittest.TestCase):
    def write(self, data, name='BOT_PLAY.bot_mindflayer-20261207-fixed'):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / name
        path.write_bytes(data)
        return path

    def test_caps_and_choices_are_read(self):
        path = self.write(save_bytes(player_record('bot_mindflayer', MINDFLAYER_CAPS),
                                     decoy=b'bot_mindflayer\0hello\0'))
        record = tb.read_save(path)
        self.assertEqual(record['quick_start']['caps'], MINDFLAYER_CAPS)
        self.assertEqual(record['player']['caps'], MINDFLAYER_CAPS)
        self.assertEqual((record['quick_start']['race'], record['quick_start']['class']), (21, 16))
        self.assertEqual(tb.cap_text(record['quick_start']['caps'][4]), '18/80')
        # life rating = 423 * 100 / (13 + 14 * 52 // 2) = 112, as life-444's death dump says
        self.assertEqual(record['life_rating'], 112)
        self.assertIn('CON 18/80', tb.caps_line(record))

    def test_invalid_caps_are_not_a_record(self):
        path = self.write(save_bytes(player_record('bot_mindflayer', [98, 138, 148, 108, 98, 128])))
        with self.assertRaises(ValueError):          # dice sum 25, not a get_max_stats roll
            tb.read_save(path)

    def test_valid_caps_rule(self):
        self.assertTrue(tb.valid_caps(MINDFLAYER_CAPS))
        self.assertFalse(tb.valid_caps([88, 88, 88, 88, 88, 88]))


class HitPointsTest(unittest.TestCase):
    """CL1 / CL7 max HP of a template (2026-12-11): n1-b lives on the 12-07 template had CL1 HP 50 (life-445), lives
    450-452 on the 12-10 template CL1 31 and CL7 74 (life-450 / 452 boards), with the same CON 17."""

    def setUp(self):
        self.src = game_source()
        if self.src is None:
            self.skipTest('no game source above the repository')

    def record(self, first_hp):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'BOT_PLAY.bot_mindflayer-20261210-fixed'
        path.write_bytes(save_bytes(player_record('bot_mindflayer', MINDFLAYER_CAPS, first_hp=first_hp)))
        return tb.add_hit_points(tb.read_save(path), self.src)

    def test_max_hp_of_the_two_templates(self):
        old, new = self.record(HP_20261207), self.record(HP_20261210)
        # Mindflayer CON -2, Magic-Eater -2, Patient +2: CON 17 -> 15 (adj_con_mhp +1: +0 at CL1, +1 at CL7)
        self.assertEqual(new['stat_use'][tb.CON], 15)
        self.assertEqual((old['max_hp'][0], old['max_hp'][6]), (50, 96))
        self.assertEqual((new['max_hp'][0], new['max_hp'][6]), (31, 74))
        line = tb.caps_line(new)
        self.assertIn('max HP CL1 31 CL7 74', line)
        self.assertIn('HP rolls CL1 31 CL7 73', line)

    def test_hp_minimums(self):
        old, new = self.record(HP_20261207), self.record(HP_20261210)
        self.assertTrue(tb.hp_accepts(old, 50, 96))
        self.assertFalse(tb.hp_accepts(old, 50, 98))
        self.assertFalse(tb.hp_accepts(new, 50, None))
        self.assertTrue(tb.hp_accepts(new, None, None))

    def test_stat_adjustments_from_the_game_tables(self):
        adj = tb.stat_adjustments(self.src, 21, 16, 10)    # Mindflayer, Magic-Eater, Patient
        self.assertEqual(adj['class_name'], 'Magic-Eater')
        self.assertEqual(adj['adjustments'], [-3 - 1 - 1, 4 + 2 - 1, 4 + 1 + 1, 0 + 2 - 2, -2 - 2 + 2, -3 + 1 + 0])


class HitPointsWithoutSourceTest(unittest.TestCase):
    def test_no_source_means_no_max_hp_and_a_failed_minimum(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'BOT_PLAY.bot_mindflayer-20261210-fixed'
        path.write_bytes(save_bytes(player_record('bot_mindflayer', MINDFLAYER_CAPS, first_hp=HP_20261210)))
        record = tb.add_hit_points(tb.read_save(path), Path(tmp.name))
        self.assertIsNone(record['max_hp'])
        self.assertFalse(tb.hp_accepts(record, 50, None))
        self.assertIn('no game source', tb.caps_line(record))


class RollScreenTest(unittest.TestCase):
    """The roll result screen (display_player): ＨＰ chp/mhp at row 10 and 所持金 at row 17 of the middle column."""

    def test_gold_and_max_hp_are_read(self):
        lines = ['                             ＨＰ                  31/  31', '                             所持金             239']
        self.assertEqual(tb.roll_screen(lines), {'gold': 239, 'max_hp': 31, 'patron': None})
        self.assertEqual(tb.roll_screen([{'text': ' Hit points             50/  50'}, ' Gold   236']),
                         {'gold': 236, 'max_hp': 50, 'patron': None})

    def test_reroll_when_gold_or_hp_is_short(self):
        self.assertTrue(tb.roll_short({'gold': 239, 'max_hp': 31}, 236, 50))
        self.assertTrue(tb.roll_short({'gold': 200, 'max_hp': 52}, 236, 50))
        self.assertFalse(tb.roll_short({'gold': 239, 'max_hp': 52}, 236, 50))
        self.assertFalse(tb.roll_short({'gold': 239, 'max_hp': 31}, 236, None))
        self.assertFalse(tb.roll_short({'gold': None, 'max_hp': None}, 236, 50))


class WarriorMageChoicesTest(unittest.TestCase):
    """The Warrior-Mage template (owner 2026-12-22): realm1 Arcane fixed by the class
    (player-realm.cpp:59, no menu), realm2 Chaos from the menu analyze_realms draws without the
    realm1 (birth-select-realm.cpp:58-75): LIFE a, SORCERY b, NATURE c, CHAOS d."""
    SOURCE = {"sex": 0, "race": 9, "class": 3, "personality": 1, "realm1": 2, "realm2": 0}

    def test_the_second_realm_key(self):
        wanted = tb.wanted_choices(self.SOURCE, pclass=6, realm2=4)
        self.assertEqual((wanted["class"], wanted["realm1"], wanted["realm2"]), (6, 7, 4))
        self.assertEqual(tb.menu_keys(wanted)["second_realm"], "d")

    def test_a_second_realm_is_required_and_checked(self):
        with self.assertRaises(ValueError):
            tb.wanted_choices(self.SOURCE, pclass=6)
        with self.assertRaises(ValueError):
            tb.wanted_choices(self.SOURCE, pclass=6, realm2=7)      # the realm1 itself
        with self.assertRaises(ValueError):
            tb.wanted_choices(self.SOURCE, pclass=7, realm1=4, realm2=9)  # no realm2 menu

    def test_the_chaos_warrior_is_unchanged(self):
        wanted = tb.wanted_choices(self.SOURCE, pclass=7, realm1=4)
        self.assertEqual(tb.menu_keys(wanted)["first_realm"], "a")
        self.assertNotIn("second_realm", tb.menu_keys(wanted))


if __name__ == '__main__':
    unittest.main()
