"""linux_soak (the server's runner): a game that ends without the death text does not discard a grown character
(supervisor 2026-12-03, n1-b life-427 Lv36 at Angband 55F replaced by a new life after 「ソフトのバグ」)."""

import tests  # noqa: F401
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import linux_soak as soak  # noqa: E402

UID = 1000


class FakeProc:
    def __init__(self, returncode):
        self.returncode = returncode
        self.pid = 0
        self.killed = False

    def poll(self):
        return None if self.killed is False and self.returncode is None else (self.returncode or -9)

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        return self.poll()


class HaltRuleTest(unittest.TestCase):
    def test_game_exit_without_death_halts_a_grown_character(self):
        self.assertEqual(soak.halt_rule_for('game-exited', False, True, 36), soak.GAME_CRASH_HALT_RULE)
        self.assertEqual(soak.halt_rule_for('game-exited', False, True, soak.HALT_LEVEL), soak.GAME_CRASH_HALT_RULE)

    def test_game_exit_below_halt_level_keeps_the_new_life(self):
        self.assertIsNone(soak.halt_rule_for('game-exited', False, True, soak.HALT_LEVEL - 1))
        self.assertIsNone(soak.halt_rule_for('game-exited', False, True, None))

    def test_death_never_halts(self):
        self.assertIsNone(soak.halt_rule_for('game-exited', True, True, 50))
        self.assertIsNone(soak.halt_rule_for('crash:x', True, False, 50))

    def test_bot_stops_keep_their_rules(self):
        self.assertEqual(soak.halt_rule_for('light:torch-worn-with-crossbow', False, False, 5), 'owner-halt')
        self.assertEqual(soak.halt_rule_for('crash:ValueError', False, False, 5), 'crash-halt')
        self.assertEqual(soak.halt_rule_for('stall:explore', False, False, 30), 'level-30-first-stop')
        self.assertIsNone(soak.halt_rule_for('stall:explore', False, False, 29))


class RunnerCrashTest(unittest.TestCase):
    """Drives the real Instance.run() over one game crash with fake processes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.soak = Path(self.tmp.name) / 'hengbot-soak'
        self.soak.mkdir()
        template = Path(self.tmp.name) / 'template.SOAK'
        template.write_bytes(b'template')
        patches = [
            mock.patch.object(soak, 'SOAK', self.soak),
            mock.patch.object(soak, 'SAVED_COPIES', self.soak / 'saved-copies'),
            mock.patch.object(soak.os, 'getuid', lambda: UID, create=True),
            mock.patch.object(soak.time, 'sleep', lambda _s: None),
            mock.patch.object(soak, 'available_kb', lambda: 10 ** 9),
            mock.patch.object(soak, 'rss_kb', lambda _p: 0),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.args = types.SimpleNamespace(code=self.tmp.name, instance='n1-b', template=str(template),
                                          dump_name='bot.txt', resume=True, hours=1.0, on_escalate='new')

    def make_life(self, index, level, save=b'panic-save'):
        life = self.soak / 'n1-b' / f'life-{index:03d}'
        for name in ('save', 'user', 'jsonlog', 'captures'):
            (life / name).mkdir(parents=True)
        (life / 'save' / f'{UID}.SOAK').write_bytes(save)
        (life / 'state.jsonl').write_text(json.dumps(
            {'turn': 5655012, 'player': {'level': level}, 'floor': {'level': 55, 'dungeon_id': 1}}) + '\n',
            encoding='utf-8')
        return life

    def run_one_crash(self, level):
        self.make_life(427, level)
        instance = soak.Instance(self.args)
        new_lives = []
        started = []

        def start_game(fresh):
            started.append(fresh)
            instance.game = FakeProc(None)

        def start_bot():
            # The game process ends abnormally under the running bot (exit status 1 after the panic save).
            instance.game = FakeProc(1)
            instance.bot = FakeProc(None)
            instance.bot_started = soak.time.time()

        instance.start_game = start_game
        instance.start_bot = start_bot
        instance.winner_seen = lambda: False
        instance.preserve = lambda reason: 'cap-' + reason
        instance.send_keys = mock.Mock(return_value=True)

        def new_life(why):
            new_lives.append(why)
            raise StopIteration(why)

        instance.new_life = new_life
        try:
            code = instance.run()
        except StopIteration:
            code = None
        return instance, code, new_lives, started

    def events(self):
        path = self.soak / 'n1-b' / 'events.jsonl'
        return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]

    def test_crash_of_a_grown_character_pauses_and_keeps_the_life(self):
        instance, code, new_lives, started = self.run_one_crash(36)
        self.assertEqual(code, 5)
        self.assertEqual(new_lives, [])
        self.assertEqual(started, [False])          # the life was continued, not created
        instance.send_keys.assert_not_called()      # a dead game is not sent keys
        paused = json.loads((self.soak / 'n1-b.paused').read_text(encoding='utf-8'))
        self.assertEqual(paused['rule'], soak.GAME_CRASH_HALT_RULE)
        self.assertEqual(paused['life'], 427)
        copy = Path(paused['crash_copy'])
        self.assertEqual(copy.parent, self.soak / 'saved-copies')
        self.assertTrue(copy.name.startswith('n1-b-life-427-crash-') and copy.name.endswith('.SOAK'))
        self.assertEqual(copy.read_bytes(), b'panic-save')
        halt = [row for row in self.events() if row['event'] == 'owner-halt']
        self.assertEqual(len(halt), 1)
        self.assertEqual(halt[0]['rule'], soak.GAME_CRASH_HALT_RULE)
        self.assertEqual(halt[0]['reason'], 'game-exited')
        self.assertEqual(halt[0]['game_returncode'], 1)
        self.assertEqual(halt[0]['level'], 36)

        # The next start (--continue, after the .paused file is removed) resumes the same life.
        again = soak.Instance(self.args)
        again.start_game = lambda fresh: started.append(fresh)
        self.assertTrue(again.continue_life())
        self.assertEqual(again.life_index, 427)
        self.assertEqual(started, [False, False])

    def test_crash_below_halt_level_starts_a_new_life(self):
        _instance, code, new_lives, _started = self.run_one_crash(soak.HALT_LEVEL - 1)
        self.assertIsNone(code)
        self.assertEqual(new_lives, ['game-exited'])
        self.assertFalse((self.soak / 'n1-b.paused').exists())
        exited = [row for row in self.events() if row['event'] == 'game-exited']
        self.assertEqual(len(exited), 1)
        self.assertEqual(exited[0]['game_returncode'], 1)

    def test_crash_copy_failure_is_recorded_not_raised(self):
        result = soak.crash_save_copy(self.soak / 'missing.SOAK', 'n1-b', 427, self.soak / 'copies', 'x')
        self.assertIsNone(result['crash_copy'])
        self.assertIn('crash_copy_error', result)


if __name__ == '__main__':
    unittest.main()
