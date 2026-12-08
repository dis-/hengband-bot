"""designed_stop_lint: every stop the policy sends on purpose is listed and classified, and a
requirement stop carries its debt (MAINTAINABILITY.md rule 2, 2026-11-27)."""

import tests  # noqa: F401
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import designed_stop_lint as lint  # noqa: E402

SOURCES = {
    'mutant': '''
STOP_REASON = "quest:blocked:mutant-tool"


def stop(policy):
    policy.last_reason = STOP_REASON
    return ""


def park(policy, why):
    policy._town_blocked_reason = "mutant-short"
    return policy._town_blocked_key(None)


def compose(policy):
    return f"town:blocked:{policy._town_blocked_reason}"


def escape(policy):
    policy.last_reason = "livelock:exhausted"


def reader(policy):
    if policy.last_reason == "livelock:exhausted":
        return 1
    if policy.last_reason.startswith("town:blocked:"):
        return 2
    return {"quest:blocked:mutant-tool": "banner"}.get(policy.last_reason)


def not_a_stop(policy):
    policy.last_reason = "town:wait-recall"
''',
}


class DesignedStopLintTest(unittest.TestCase):
    def test_sent_stops_are_sites_and_reads_are_not(self):
        sites = lint.stop_sites(SOURCES)
        self.assertEqual(sorted(sites), [
            'mutant:escape: livelock:exhausted',
            'mutant:park: town:blocked:mutant-short',
            'mutant:stop: quest:blocked:mutant-tool',
        ])
        self.assertEqual(sites['mutant:escape: livelock:exhausted'][2], 'final')
        self.assertEqual(sites['mutant:park: town:blocked:mutant-short'][2], 'town-fuse')

    def test_unlisted_and_requirement_without_debt_fail(self):
        sites = lint.stop_sites(SOURCES)
        entries = {
            'mutant:escape: livelock:exhausted': {'kind': 'mechanism'},
            'mutant:park: town:blocked:mutant-short': {'kind': 'requirement'},
            'mutant:gone: town:blocked:old': {'kind': 'mechanism'},
        }
        failures, stale = lint.check(sites, entries)
        self.assertEqual(len(failures), 2)
        self.assertTrue(any('without "debt"' in failure for failure in failures))
        self.assertTrue(any('unlisted' in failure and 'mutant-tool' in failure for failure in failures))
        self.assertEqual(stale, ['mutant:gone: town:blocked:old'])

    def test_requirement_with_debt_and_bad_kind(self):
        sites = {'m:f: town:blocked:x': ('m', 1, 'town-fuse')}
        self.assertEqual(lint.check(sites, {'m:f: town:blocked:x': {'kind': 'requirement', 'debt': 'why'}}),
                         ([], []))
        failures, _ = lint.check(sites, {'m:f: town:blocked:x': {'kind': 'unclassified'}})
        self.assertEqual(len(failures), 1)

    def test_halting_vocabulary(self):
        self.assertEqual(lint.halts('town:blocked:departure-unsatisfiable'), 'final')
        self.assertEqual(lint.halts('town:blocked:stage-deadline:shop'), 'final')
        self.assertEqual(lint.halts('town:blocked:anything'), 'town-fuse')
        self.assertEqual(lint.halts('quest:blocked:hold'), 'blocked')
        self.assertIsNone(lint.halts('livelock:ascend'))
        self.assertIsNone(lint.halts('town:blocked'))

    def test_repository_sites_are_all_classified(self):
        sites = lint.stop_sites(lint.repository_sources())
        failures, _stale = lint.check(sites, lint.load_list())
        self.assertEqual(failures, [])

    def test_choose_key_hands_its_key_to_the_blocked_carry_last(self):
        """A town:blocked:* reason carries only the halt (town_blocked_carry, 2026-11-30)."""
        def policy(body):
            return {'policy': 'class HengbotPolicy:\n    def choose_key(self, snapshot):\n'
                              + ''.join(f'        {line}\n' for line in body) + '        return key\n'}
        self.assertEqual(lint.carry_seam_failures(policy([
            'key = self._choose_key(snapshot)',
            'key = town_blocked_carry.carry(self, snapshot, key)'])), [])
        self.assertEqual(len(lint.carry_seam_failures(policy(['key = self._choose_key(snapshot)']))), 1)
        later = lint.carry_seam_failures(policy([
            'key = town_blocked_carry.carry(self, snapshot, key)', 'key = "5"']))
        self.assertEqual(len(later), 1)
        self.assertIn('writes the key again', later[0])
        self.assertEqual(lint.carry_seam_failures(lint.repository_sources()), [])

    def test_a_route_with_no_step_never_stops_the_town(self):
        """Route-none class check (n1-a life-546 2026-12-01 11:22:56): the full-Home relief named
        town:blocked:home-full-surplus-store-unreachable when its walk had no step."""
        planted = {'policy_home': '''
class HomeMixin:
    def _home_full_relief_route_key(self, snapshot, relief, sale):
        step = self._shopping_approach_step(snapshot, sale[1], requester="home-visit")
        if step is None and relief.sweep:
            self._end_home_junk_sweep()
            return None
        if step is None:
            self._town_blocked_reason = "home-full-surplus-store-unreachable"
            return self._town_blocked_key(snapshot)
        return self._shopping_approach_key(snapshot, step, "shop:travel")

    def fall_through(self, snapshot):
        step = self._shopping_approach_step(snapshot, 3)
        if step is not None:
            return self._shopping_approach_key(snapshot, step, "shop:travel")
        self._town_blocked_reason = "temple-unreachable"
        return self._town_blocked_key(snapshot)

    def closes(self, snapshot):
        if (step := self._shopping_approach_step(snapshot, 1)) is None:
            return self._home_full_relief_close_key(snapshot, store_unreachable=True)
        if snapshot.store is None:
            self._town_blocked_reason = "not-on-the-route-branch"
        return step
'''}
        failures, stale = lint.route_none_failures(planted, essential={})
        named = sorted(failure.split(': ', 2)[1].split()[0] for failure in failures)
        self.assertEqual(named, ['policy_home:HomeMixin._home_full_relief_route_key'] * 2
                         + ['policy_home:HomeMixin.fall_through'] * 2, failures)
        self.assertEqual(stale, [])
        listed, stale = lint.route_none_failures(
            planted, essential={'policy_home:HomeMixin.fall_through': 'why',
                                'policy_home:HomeMixin.gone': 'why'})
        self.assertEqual(len(listed), 2)
        self.assertEqual(stale, ['policy_home:HomeMixin.gone'])

    def test_the_repository_routes_close_their_work(self):
        self.assertEqual(lint.route_none_failures(lint.repository_sources()), ([], []))
        # No route's None may stop the town: the last exception (the food restock) closed its
        # work on 2026-12-01 (n1-a life-546 20:44:06, town:blocked:restock-store-unreachable).
        self.assertEqual(lint.ROUTE_NONE_ESSENTIAL, {})

    def test_an_equipment_terminal_never_halts_unlisted(self):
        """Equipment-terminal class check (n1-a life-546 2026-12-01 17:37:31): the swap's repeated
        Home route failure halted under equipment-transaction:home-route-repeat-terminal with
        every slot worn."""
        repeat = 'equipment-transaction:home-route-repeat-terminal'
        restore = 'equipment-transaction:restore-blocked-terminal'
        sites = {
            f'policy_equipment:EquipmentMixin._abandon_blocked_equipment_transaction: {repeat}':
                ('policy_equipment', 10, 'final'),
            'policy:HengbotPolicy._choose_key: equipment-transaction:deposit-home-full-stop':
                ('policy', 20, 'final'),
        }
        failures, stale = lint.equipment_terminal_failures(sites, final_reasons=frozenset(),
                                                           halting={})
        self.assertEqual(len(failures), 1, failures)
        self.assertIn(repeat, failures[0])
        self.assertEqual(stale, [])
        # A reason registered as a final stop halts wherever it is sent.
        failures, _stale = lint.equipment_terminal_failures(
            {}, final_reasons=frozenset({repeat, 'livelock:exhausted'}), halting={})
        self.assertEqual(len(failures), 1, failures)
        self.assertTrue(failures[0].startswith(f'POLICY_FINAL_STOP_REASONS: {repeat}'))
        # Listed with the invariant it protects: allowed; a listed reason no longer halting is stale.
        failures, stale = lint.equipment_terminal_failures(
            sites, final_reasons=frozenset({restore}),
            halting={repeat: 'why', restore: 'why', 'equipment-transaction:gone-terminal': 'why'})
        self.assertEqual(failures, [])
        self.assertEqual(stale, ['equipment-transaction:gone-terminal'])

    def test_the_repository_equipment_terminals_are_listed(self):
        sites = lint.stop_sites(lint.repository_sources())
        self.assertEqual(lint.equipment_terminal_failures(sites), ([], []))
        self.assertNotIn('equipment-transaction:home-route-repeat-terminal', lint.FINAL_REASONS)

    def test_an_equipment_refusal_without_failure_memory_needs_a_closing_resolver(self):
        """Equipment refusal class check (n1-a life-546 2026-12-05 11:13:47): the swap's Home route
        refused while the full-Home record stood, the abandoned swap planned again unchanged, 16
        alternating waits until town:blocked:stage-deadline:equipment."""
        source = '''
class EquipmentMixin:
    def _abandon_blocked_equipment_transaction(self, snapshot=None):
        session = self._equipment_transaction_session
        route_blocked = "route-gone" in getattr(session, "blockers", ())
        retired = "never-sent" in session.blockers
    def _town_key(self, snapshot):
        self._block_equipment_transaction("route-gone")
        self._block_equipment_transaction("piece-refused")
    def _close_route(self, snapshot):
        self._equipment_transaction_visit_closure = {"reason": "x"}
    def _not_a_closer(self, snapshot):
        self._equipment_transaction_session = None
'''
        sources = {'policy_equipment': source}
        with TemporaryDirectory() as raw:
            root = Path(raw)
            # Unlisted: the exempt blocker a block sends; the one nobody sends and the one with
            # failure memory are not of the class.
            failures = lint.equipment_refusal_failures(sources, resolutions={}, root=root)
            self.assertEqual(len(failures), 1, failures)
            self.assertIn("'route-gone'", failures[0])
            # Listed with a resolver that does not close, and a missing property test.
            failures = lint.equipment_refusal_failures(
                sources, resolutions={'route-gone': (('_not_a_closer',), 'p.py')}, root=root)
            self.assertEqual(len(failures), 2, failures)
            (root / 'p.py').write_text('route-gone _close_route', encoding='utf-8')
            self.assertEqual(lint.equipment_refusal_failures(
                sources, resolutions={'route-gone': (('_close_route',), 'p.py')}, root=root), [])
            # A listed blocker no longer exempt or no longer sent is stale.
            failures = lint.equipment_refusal_failures(
                sources, resolutions={'route-gone': (('_close_route',), 'p.py'),
                                      'never-sent': (('_close_route',), 'p.py')}, root=root)
            self.assertEqual(len(failures), 1, failures)
            self.assertIn('never-sent', failures[0])

    def test_the_repository_equipment_refusals_close_the_swap(self):
        self.assertEqual(lint.equipment_refusal_failures(lint.repository_sources()), [])


    def test_a_quest_block_meaning_nothing_left_never_halts_unlisted(self):
        """Quest give-up class check (n1-b life-424 2026-12-01 19:57:24): quest:blocked:sweep-nothing-comes
        halted the bot with three Dagons asleep in a room the plan's walk may not enter.  A quest block
        meaning "nothing left to do here" ends in leaving the quest, unless listed with its debt."""
        sites = {
            'mutant:_advance: quest:blocked:mutant-nothing-comes': ('mutant', 10, 'final'),
            'mutant:_walk: quest:blocked:mutant-no-route': ('mutant', 20, 'blocked'),
            'mutant:_patrol: quest:blocked:mutant-rounds': ('mutant', 30, 'blocked'),
            # Not of the class: a mechanism of its own meaning.
            'mutant:_door: quest:blocked:mutant-door-locked': ('mutant', 40, 'final'),
            'mutant:_town: town:blocked:mutant-nothing-left': ('mutant', 50, 'town-fuse'),
        }
        failures, stale = lint.quest_give_up_failures(sites, final_reasons=frozenset(), debt={})
        self.assertEqual(len(failures), 3, failures)
        self.assertTrue(all('nothing left to do here' in failure for failure in failures))
        self.assertEqual(stale, [])
        # A final reason of that meaning halts wherever it is sent; the navigator's named one too.
        failures, _stale = lint.quest_give_up_failures(
            {'n:decide: quest:blocked:execute': ('n', 1, 'blocked')},
            final_reasons=frozenset({'quest:blocked:sweep-nothing-left'}), debt={})
        self.assertEqual(len(failures), 2, failures)
        self.assertTrue(failures[1].startswith('POLICY_FINAL_STOP_REASONS: quest:blocked:sweep-nothing-left'))
        # Listed with its debt: allowed; a listed reason no longer sent is stale (the list only shrinks).
        failures, stale = lint.quest_give_up_failures(
            sites, final_reasons=frozenset(),
            debt={'quest:blocked:mutant-nothing-comes': 'why', 'quest:blocked:mutant-no-route': 'why',
                  'quest:blocked:mutant-rounds': 'why', 'quest:blocked:gone-rounds': 'why'})
        self.assertEqual(failures, [])
        self.assertEqual(stale, ['quest:blocked:gone-rounds'])

    def test_the_repository_quest_blocks_leave_or_are_listed(self):
        sites = lint.stop_sites(lint.repository_sources())
        self.assertEqual(lint.quest_give_up_failures(sites), ([], []))
        # The room sweep's ends give the quest up (quest_sweep_end): neither stop is sent any more.
        for reason in ('quest:blocked:sweep-nothing-comes', 'quest:blocked:sweep-nothing-left'):
            self.assertNotIn(reason, lint.FINAL_REASONS)
            self.assertNotIn(reason, lint.QUEST_GIVE_UP_DEBT)
            self.assertFalse(any(key.endswith(': ' + reason) for key in sites), reason)

    def test_a_survival_halt_goes_through_the_one_adequacy_answer(self):
        """Survival-halt class check (n1-a life-546 2026-12-01 22:22:43,
        town:blocked:survival:food_ready with 15 Rations' worth and a dive eating 10)."""
        sources = lint.repository_sources()
        self.assertEqual(lint.survival_halt_failures(sources), [])
        planted = dict(sources)
        planted['policy'] = planted['policy'] + """

def _food_adequate(self, snapshot):
    return zul_trip.extra_food_items(self, snapshot) == 0
"""
        planted['policy_shop'] = planted['policy_shop'] + """

def park(policy):
    policy._town_blocked_reason = f"survival:{'food_ready'}"
"""
        failures = lint.survival_halt_failures(planted)
        self.assertTrue(any('extra_food_items' in failure for failure in failures), failures)
        self.assertTrue(any(failure.startswith('policy_shop.py') for failure in failures), failures)
        planted = dict(sources)
        planted['town_terminal'] = planted['town_terminal'].replace(
            'departure_leaf_classes.departs_when_spent(', 'departs_when_spent_elsewhere(')
        self.assertTrue(lint.survival_halt_failures(planted))

    def test_every_must_have_leaf_lists_its_producers(self):
        """n1-b life-426 2026-12-01 23:29:22: combat_weapon_ready halted with the sword in the pack."""
        sources = lint.repository_sources()
        self.assertEqual(lint.must_have_producer_failures(sources), [])
        missing = dict(lint.MUST_HAVE_PRODUCERS)
        missing.pop('combat_weapon_ready')
        self.assertTrue(any('combat_weapon_ready' in failure
                            for failure in lint.must_have_producer_failures(sources, missing)))
        gone = dict(lint.MUST_HAVE_PRODUCERS, combat_weapon_ready=('_no_such_producer',))
        self.assertTrue(any('_no_such_producer' in failure
                            for failure in lint.must_have_producer_failures(sources, gone)))
        planted = dict(sources)
        planted['departure_rescues'] = planted['departure_rescues'].replace(
            'reclaim_at_town_end(', 'reclaim(')
        self.assertTrue(any('reclaim_at_town_end' in failure
                            for failure in lint.survival_halt_failures(planted)))
        # n1-e life-005 2026-12-08 17:07:36: the weapon leaf without its re-arm rescue.
        planted = dict(sources)
        planted['departure_rescues'] = planted['departure_rescues'].replace(
            '"combat_weapon_ready": Rescue(("combat-rearm",))', '"combat_weapon_ready": Rescue(())')
        self.assertTrue(any('combat-rearm' in failure
                            for failure in lint.survival_halt_failures(planted)))

    def test_every_must_have_leaf_lists_the_property_of_its_restore(self):
        """n1-a life-546 2026-12-05 03:12: combat_weapon_ready halted with the war hammer worn in
        the off hand beside the digger; the listed re-arm read only the pack."""
        sources = lint.repository_sources()
        leaves = list(lint.MUST_HAVE_PRODUCERS)
        self.assertEqual(lint.must_have_restore_failures(leaves, lint.MUST_HAVE_PRODUCERS), [])
        missing = dict(lint.MUST_HAVE_RESTORE_PROPERTIES)
        missing.pop('combat_weapon_ready')
        self.assertTrue(any('combat_weapon_ready' in failure
                            for failure in lint.must_have_producer_failures(
                                sources, properties=missing)))
        for entry in ('tests/test_no_such_property.py', 'tests/__init__.py',
                      'debt:  '):
            wrong = dict(lint.MUST_HAVE_RESTORE_PROPERTIES, combat_weapon_ready=entry)
            self.assertTrue(lint.must_have_restore_failures(
                leaves, lint.MUST_HAVE_PRODUCERS, wrong), entry)


if __name__ == '__main__':
    unittest.main()
