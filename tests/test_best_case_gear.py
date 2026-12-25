"""best_case_gear: the hidden abilities of an unread ego and the judgement's rounds (no board)."""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from hengbot import best_case_gear as judged
from hengbot.equipment_optimizer import OwnedEquipment, OwnedEquipmentCatalog, equipment_move_identity
from hengbot.model import InventoryItem
from hengbot.store_sale import _value_knowledge

DEFENDER, ANIMAL_SLAYER, TROLL_SLAYER = 65, 88, 93   # lib/edit/EgoDefinitions.jsonc ids
FLAG = _value_knowledge()["flag_numbers"]


def sword(name, ego_id=0, *, origin="home", **fields):
    item = InventoryItem(**{
        "slot": "home", "name": name, "count": 1, "tval": 23, "sval": 16, "aware": True, "known": True,
        "fully_known": not ego_id, "is_equipment": True, "is_ego": bool(ego_id), "ego_id": ego_id, **fields})
    return OwnedEquipment(f"{origin}:{name}", item, origin)


class HiddenOutcomesTest(unittest.TestCase):
    def test_one_resistance_is_never_two(self):
        cases = judged.best_cases(sword("defender", DEFENDER))
        optional = {FLAG[name] for name in ("RES_SOUND", "RES_CHAOS", "RES_NETHER", "RES_TIME")}
        self.assertGreater(len(cases), 5)
        self.assertTrue(all(len(optional & case.item.known_flags) <= 1 for case in cases))
        self.assertTrue(any(FLAG["RES_CHAOS"] in case.item.known_flags for case in cases))
        self.assertTrue(all({FLAG["SUST_INT"], FLAG["FREE_ACT"]} <= case.item.known_flags
                            and case.item.fully_known for case in cases))

    def test_an_ego_with_nothing_optional_is_one_case(self):
        self.assertEqual(len(judged.best_cases(sword("troll", TROLL_SLAYER))), 1)

    def test_what_is_not_judged(self):
        self.assertIsNone(judged.best_cases(sword("art", DEFENDER, is_artifact=True)))
        self.assertIsNone(judged.best_cases(sword("worn", DEFENDER, origin="equipped")))
        self.assertIsNone(judged.best_cases(sword("ring", DEFENDER, tval=45)))
        self.assertIsNone(judged.best_cases(sword("no such ego", 9999)))
        # A row read before the board's ego_id was kept waits as before.
        self.assertFalse(judged.judgeable(sword("old", is_ego=True, fully_known=False).item))


class JudgeTest(unittest.TestCase):
    def setUp(self):
        self.worn = sword("worn", origin="equipped")
        self.items = (self.worn, sword("a", DEFENDER), sword("b", TROLL_SLAYER),
                      sword("c", ANIMAL_SLAYER), sword("art", DEFENDER, is_artifact=True))

    def identity(self, name):
        return next(equipment_move_identity(owned.item) for owned in self.items
                    if owned.item.name == name)

    def judge(self, order):
        """The search wears the first piece of ``order`` in the field."""
        def search(field):
            names = [owned.item.name for owned in field]
            best = next(name for name in order if name in names)
            return [[next(
                owned.id for owned in field if owned.item.name == best)]]
        return judged.judge_best_cases(search, self.items)

    def test_rounds_until_no_hope_is_chosen(self):
        answer = self.judge(["b", "worn"])
        self.assertTrue(answer["complete"])
        self.assertEqual(answer["rounds"], 2)
        self.assertEqual(answer["verdicts"], {
            self.identity("a"): judged.SELL, self.identity("b"): judged.IDENTIFY,
            self.identity("c"): judged.SELL, self.identity("art"): judged.IDENTIFY})
        self.assertEqual(answer["basis"], [self.identity("worn")])

    def test_no_answer_sells_nothing(self):
        answer = judged.judge_best_cases(lambda field: None, self.items)
        self.assertFalse(answer["complete"])
        self.assertNotIn(judged.SELL, answer["verdicts"].values())

    def test_the_answer_stands_while_its_basis_is_owned(self):
        catalog = OwnedEquipmentCatalog()
        catalog.complete_home_scan([owned.item for owned in self.items[1:]])
        catalog.refresh_carried((), [self.worn.item])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / judged.FILE
            policy = SimpleNamespace(_equipment_catalog=catalog, _best_case_gear_path=path)
            judged.write_answer(path, self.judge(["b", "worn"]))
            judged.refresh_sold_unread(policy, None)
            sold = {owned.item.name for owned in catalog.items if owned.sold_unread}
            self.assertEqual(sold, {"a", "c"})
            self.assertFalse(any(owned.identification_incomplete for owned in catalog.items
                                 if owned.sold_unread))
            self.assertFalse(judged.judgement_due(policy, self.items))
            catalog.refresh_carried((), ())
            judged.refresh_sold_unread(policy, None)
            self.assertFalse(judged.sold_unread(policy, self.items[1].item))
            self.assertTrue(judged.judgement_due(policy, self.items))
            path.write_text("{broken", encoding="utf-8")
            judged.refresh_sold_unread(policy, None)
            self.assertFalse(catalog.sold_unread)


if __name__ == "__main__":
    unittest.main()
