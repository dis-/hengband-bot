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


def player_record(name, caps, own_caps=None, hp_max=423, hit_die=13):
    s16 = lambda v: struct.pack('<h', v)  # noqa: E731
    out = bytearray()
    for text in (name, '(セーブ)', ''):
        out += text.encode('utf-8') + b'\0'
    out += bytes([0, 21, 16, 10, 0, 0])                       # sex race class personality realm1 realm2
    out += s16(101) + s16(64) + s16(117) + s16(37) + struct.pack('<i', 236)
    out += b''.join(s16(v) for v in [17, 17, 9, 16, 17, 10])  # stat_max
    out += b''.join(s16(v) for v in caps)                     # stat_max_max
    out += b''.join(s16(hp_max * (i + 1) // 50) for i in range(50))
    out += s16(0) + b''.join(s16(0) for _ in range(8))
    out += b'line\0' * 4 + b'\0' + b'\x01'                    # history, unused 0, quick_ok
    out += b'line\0' * 4
    out += bytes([21, 16, 10, 0, 0, 0, 0, hit_die]) + struct.pack('<H', 120) + s16(101) + s16(64) + s16(117)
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


if __name__ == '__main__':
    unittest.main()
