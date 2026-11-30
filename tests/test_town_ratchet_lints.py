"""The town ratchet lints (2026-11-30): affordability_lint, pack_slot_lint,
store_attempt_ledger_lint and designed_stop_lint's requirement ratchet fail on an injected
violation and pass on the tree (MAINTAINABILITY.md 2 and 3)."""

import tests  # noqa: F401
import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import affordability_lint  # noqa: E402
import designed_stop_lint  # noqa: E402
import pack_slot_lint  # noqa: E402
import ratchet_baseline  # noqa: E402
import store_attempt_ledger_lint  # noqa: E402

AFFORDABILITY = '''
def pick(snapshot, item, quantity, gold):
    if item.price * quantity <= snapshot.player.gold:
        return 1
    if snapshot.player.gold - item.price >= 500:
        return 2
    cheap = [it for it in snapshot.items if it.price <= gold]
    return snapshot.player.gold > 10 or item.price > 3 or cheap
'''
PACK_SLOTS = '''
from hengbot.policy_constants import HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS, PACK_CAPACITY


def fits(snapshot):
    free = PACK_CAPACITY - len(snapshot.inventory)
    if len(snapshot.inventory) >= PACK_CAPACITY:
        return False
    if PACK_CAPACITY - len(snapshot.inventory) <= max(HOME_BATCH_RESERVED_SLOTS, 1):
        return False
    return free >= MIN_FREE_PACK_SLOTS and len(snapshot.equipment) > 2
'''
LEDGER = '''
def tried(policy, store):
    if store in policy._town_store_attempted:
        return True
    policy._town_store_attempted[store] = 1
    return getattr(policy, "_town_store_attempted", {})
'''


def run(lint, argv=(), **paths):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = lint.main(list(argv), **paths)
    return code, out.getvalue()


class InjectedViolationTest(unittest.TestCase):
    """Copy a lint's view of one tree to a temp dir, record its baseline, add one violation."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = self.tmp / 'hengbot'
        self.root.mkdir()
        self.baseline = self.tmp / 'baseline.json'

    def ratchet(self, lint, filename, source, violation):
        (self.root / filename).write_text(source, encoding='utf8')
        paths = dict(root=self.root, baseline=self.baseline)
        self.assertEqual(run(lint, ['--write-baseline'], **paths)[0], 0)
        self.assertEqual(run(lint, **paths)[0], 0)
        (self.root / filename).write_text(source + violation, encoding='utf8')
        code, out = run(lint, **paths)
        self.assertEqual(code, 1, out)
        # --write-baseline refuses to raise a count without a reason, then takes one.
        self.assertEqual(run(lint, ['--write-baseline'], **paths)[0], 1)
        self.assertEqual(run(lint, ['--write-baseline', '--allow-increase', 'test'], **paths)[0], 0)
        self.assertEqual(json.loads(self.baseline.read_text(encoding='utf8'))['increases'][-1]['reason'],
                         'test')
        # A new file is over its baseline of 0.
        (self.root / 'town_new.py').write_text(violation, encoding='utf8')
        self.assertEqual(run(lint, **paths)[0], 1)
        # Lowering needs no reason.
        for path in self.root.glob('*.py'):
            path.write_text('', encoding='utf8')
        self.assertEqual(run(lint, ['--write-baseline'], **paths)[0], 0)
        return out

    def test_affordability(self):
        found = affordability_lint.findings_in(AFFORDABILITY, 'mutant.py')
        self.assertEqual(len(found), 3, found)
        self.assertEqual(affordability_lint.findings_in(AFFORDABILITY, 'item_reservation.py'), [])
        out = self.ratchet(affordability_lint, 'mutant.py', AFFORDABILITY,
                           '\n\ndef more(item, snapshot):\n    return item.price <= snapshot.player.gold\n')
        self.assertIn('purchase_funded', out)

    def test_pack_slots(self):
        found = pack_slot_lint.findings_in(PACK_SLOTS, 'policy_shop.py')
        self.assertEqual([f.line for f in found], [6, 7, 9, 11], found)
        self.assertEqual(pack_slot_lint.findings_in(PACK_SLOTS, 'quest_mutant.py'), [])
        self.assertEqual(pack_slot_lint.findings_in(PACK_SLOTS, 'town_pack_budget.py'), [])
        self.ratchet(pack_slot_lint, 'policy.py', PACK_SLOTS,
                     '\n\ndef more(snapshot):\n    return PACK_CAPACITY - len(snapshot.inventory)\n')

    def test_store_attempt_ledger(self):
        found = store_attempt_ledger_lint.findings_in(LEDGER, 'mutant.py')
        self.assertEqual([f.expression for f in found],
                         ['reads ._town_store_attempted', 'reads ._town_store_attempted',
                          "names '_town_store_attempted'"])
        self.assertEqual(store_attempt_ledger_lint.findings_in(LEDGER, 'town_visit.py'), [])
        self.ratchet(store_attempt_ledger_lint, 'mutant.py', LEDGER,
                     '\n\ndef more(policy):\n    policy._town_store_attempted.clear()\n')


class TreeTest(unittest.TestCase):
    def test_the_tree_passes(self):
        for lint in (affordability_lint, pack_slot_lint, store_attempt_ledger_lint):
            with self.subTest(lint=lint.__name__):
                code, out = run(lint)
                self.assertEqual(code, 0, out)


class StoreSettlementClassTest(unittest.TestCase):
    """The class C6 check (2026-12-01, n1-a life-546): a new reason that leaves a store page
    without being classified, an unwired reader, or a settlement touched outside its owner fails."""

    @classmethod
    def setUpClass(cls):
        from hengbot.store_settlement import classified
        cls.classified = staticmethod(classified)
        cls.sources = store_attempt_ledger_lint.tree_sources()

    def check(self, sources):
        return store_attempt_ledger_lint.class_findings(sources, self.classified)

    def test_the_tree_passes(self):
        self.assertEqual(self.check(self.sources), [])

    def test_a_new_leave_reason_fails(self):
        mutant = ('def leave(self, snapshot):\n'
                  '    self.last_reason = "shop:new-refusal-leave"\n'
                  '    return LEAVE_STORE_KEY\n'
                  'def sell(self, snapshot, item):\n'
                  '    return self._store_sell_key(snapshot, item, "x",'
                  ' rejected_reason="shop:another-refusal")\n')
        problems = self.check({**self.sources, 'mutant.py': mutant})
        self.assertEqual(len(problems), 2, problems)
        self.assertIn('shop:new-refusal-leave', problems[0])
        self.assertIn('shop:another-refusal', problems[1])

    def test_an_unwired_reader_fails(self):
        source = self.sources['policy_home.py'].replace(
            'store_settlement.open_sale_stores(', 'store_settlement_open_sale_stores_removed(')
        problems = self.check({**self.sources, 'policy_home.py': source})
        self.assertTrue(any('_overweight_surplus_sale_key does not call open_sale_stores' in p
                            for p in problems), problems)

    def test_a_settlement_touched_outside_its_owner_fails(self):
        mutant = 'def forget(policy):\n    policy._town_visit_ledger.settled_purposes.clear()\n'
        problems = self.check({**self.sources, 'mutant.py': mutant})
        self.assertEqual(len(problems), 1, problems)


class DesignedStopRatchetTest(unittest.TestCase):
    SITES = {
        'm:f: town:blocked:x': ('m', 1, 'town-fuse'),
        'm:g: quest:blocked:y': ('m', 2, 'blocked'),
    }
    ENTRIES = {
        'm:f: town:blocked:x': {'kind': 'mechanism'},
        'm:g: quest:blocked:y': {'kind': 'requirement', 'debt': 'why'},
    }

    def test_counts_and_a_new_requirement_fails(self):
        counts = designed_stop_lint.ratchet_counts(self.SITES, self.ENTRIES)
        self.assertEqual(counts, {'requirement': 1, 'town_blocked': 1})
        self.assertEqual(designed_stop_lint.ratchet_failures(counts, counts), [])
        sites = {**self.SITES, 'm:h: town:blocked:z': ('m', 3, 'town-fuse')}
        entries = {**self.ENTRIES, 'm:h: town:blocked:z': {'kind': 'requirement', 'debt': 'new'}}
        failures = designed_stop_lint.ratchet_failures(
            designed_stop_lint.ratchet_counts(sites, entries), counts)
        self.assertEqual(len(failures), 2)
        self.assertTrue(all('MAINTAINABILITY.md 2' in failure for failure in failures))

    def test_write_refuses_to_raise_without_a_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'baseline.json'
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(designed_stop_lint.write_baseline({'requirement': 1}, [], path), 0)
                self.assertEqual(designed_stop_lint.write_baseline({'requirement': 2}, [], path), 1)
                self.assertEqual(designed_stop_lint.write_baseline(
                    {'requirement': 2}, ['--allow-increase', 'owner asked'], path), 0)
                self.assertEqual(designed_stop_lint.write_baseline({'requirement': 0}, [], path), 0)
            self.assertEqual(designed_stop_lint.load_baseline(path), {'requirement': 0})

    def test_allow_reason_needs_text(self):
        self.assertIsNone(ratchet_baseline.allow_reason(['--allow-increase']))
        self.assertEqual(ratchet_baseline.allow_reason(['--allow-increase', ' x ']), 'x')


if __name__ == '__main__':
    unittest.main()
