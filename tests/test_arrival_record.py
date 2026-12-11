"""The late-game records (supervisor 2026-12-10): the 50F+ arrival lines (arrival_record), the
speed items' lines (speed_item_record), the town visits' time (town_visit_record), the true
*Destruction* failures and the heartbeat's block (life_records), and the reader
(scripts/arrival_report.py).  Record only: written through life_records ``observe`` as cli does,
restarted through life_records ``restore`` as a new process does.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import importlib.util
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import (arrival_record, destruction_use, life_records, speed_item_record,
                     town_visit_record)
from hengbot.model import (STORE_HOME, InventoryItem, MonsterState, PlayerState, Position,
                           Snapshot, StoreState, SV_POTION_RESTORE_MANA, TVAL_POTION)

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("arrival_report", ROOT / "scripts" / "arrival_report.py")
arrival_report = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(arrival_report)

TR_SPEED = 12
RING, SV_SPEED = 45, 31
BOOTS = 30


def monster(index=1, distance=5, level=60, asleep=False, friendly=False):
    return MonsterState(index=index, position=Position(1, index), hp=100, max_hp=100,
                        distance=distance, friendly=friendly, pet=False, asleep=asleep,
                        level=level)


def item(name, tval, sval, pval=0, speed=False, aware=True, slot="a", count=1):
    return InventoryItem(slot=slot, name=name, count=count, tval=tval, sval=sval, aware=aware,
                         known=True, pval=pval,
                         known_flags=frozenset({TR_SPEED}) if speed else frozenset())


def board(*, depth=0, dungeon=1, turn=1000, hp=500, max_hp=500, level=40, recalling=False,
          messages=(), visible=(), detected=(), inventory=(), equipment=(), store=None,
          speed=110, abilities=frozenset({"free_action", "resist_pois"}), recall_depth=0):
    in_town = depth == 0
    player = PlayerState(position=Position(5, 5), hp=hp, max_hp=max_hp, mp=0, max_mp=0,
                         level=level, speed=speed, recalling=recalling, abilities=abilities)
    return Snapshot(player=player, grids={}, visible_monsters=list(visible),
                    detected_monsters=list(detected), turn=turn,
                    floor_key=(0 if in_town else dungeon, depth, 0), town_flag=in_town,
                    messages=tuple(messages), inventory=list(inventory),
                    equipment=list(equipment), equipment_observed=True,
                    store=None if store is None else StoreState(store_type=store),
                    recall_depth=recall_depth)


def recorded_policy(directory):
    policy = SimpleNamespace(last_reason=None)
    policy._life_summary_path = Path(directory) / life_records.SUMMARY_FILE
    return policy


def observe(policy, snapshot, reason="explore", key=";2", now=0.0, facts=None):
    return life_records.observe(policy, snapshot, key, reason, facts, now, 10_000)


def lines(directory, name=arrival_record.FILE):
    path = Path(directory) / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class _Scratch(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.policy = recorded_policy(self.scratch.name)


class ArrivalLineTest(_Scratch):
    def test_a_recall_landing_its_first_decisions_and_the_stairs_down(self):
        observe(self.policy, board(turn=10), reason="town:read-recall")
        observe(self.policy, board(turn=20, recalling=True), reason="town:wait")
        tiers = {"threat_tiers": {"tier": "T1", "instant_death": True},
                 "deep_exposure": {"instant_death": False, "in_fire": 1}}
        landing = board(depth=85, turn=30, hp=480, visible=[monster(1, 7, 70, asleep=True)],
                        detected=[monster(2, 15, 88), monster(3, 3, 40, friendly=True)],
                        speed=125)
        observe(self.policy, landing, reason="emergency:teleport", key="rd", now=1000.0,
                facts=tiers)
        observe(self.policy, board(depth=85, turn=40, hp=300), reason="emergency:destruction",
                key="mA3")
        observe(self.policy, board(depth=85, turn=50, hp=350,
                                   messages=("オークを葬り去った。", "ポーションを拾った(c)を拾った。",
                                             "*破壊*の杖(d)を拾った。")),
                reason="explore", key=";2")
        observe(self.policy, board(depth=85, turn=60, hp=400), reason="explore")
        self.assertEqual(lines(self.scratch.name), [])   # still open
        observe(self.policy, board(depth=86, turn=70), reason="descend")
        (line,) = lines(self.scratch.name)
        self.assertEqual((line["t"], line["w"], line["dg"], line["d"], line["how"]),
                         (30, 1000, 1, 85, "recall"))
        self.assertEqual((line["lv"], line["hp"], line["mhp"], line["sp"], line["cs"]),
                         (40, 480, 500, 15, 15))   # no haste shown: +15 is permanent
        self.assertIn("telepathy", line["ab"])
        self.assertIn("chaos", line["ab"])
        self.assertNotIn("pois", line["ab"])
        self.assertEqual(line["h"], {"v": 1, "s": 1, "ml": 88, "aw": True, "nd": 7, "t1": True,
                                     "id": True, "idf": False, "lof": 1})
        self.assertEqual(line["fd"], [["emergency:teleport", "rd", 480],
                                      ["emergency:destruction", "mA3", 300],
                                      ["explore", ";2", 350]])
        self.assertEqual((line["lt"], line["gt"], line["dec"], line["end"], line["lr"]),
                         (60, 30, 4, "stairs_down", "explore"))
        self.assertEqual((line["mh"], line["k"], line["pk"]), (0.6, 1, 2))
        self.assertEqual(line["esc"], {"teleport": 1})
        life = life_records.state(self.policy)
        self.assertEqual(life.arrivals.open["how"], "stairs_down")
        self.assertEqual(life.arrivals.count, 2)

    def test_the_ways_off_a_floor(self):
        # (the floor's last decision's reason, the next floor's board, how the floor ended)
        cases = [
            ("explore", board(depth=60, turn=110, messages=arrival_record.TRAPDOOR_MESSAGES[:1]),
             "trapdoor"),
            ("threat_escape:teleport-level", board(depth=58, turn=120), "teleport_level"),
            ("explore", board(depth=57, turn=130), "stairs_up"),
        ]
        observe(self.policy, board(depth=59, turn=100))
        for leave_reason, snapshot, end in cases:
            with self.subTest(end):
                floor = life_records.state(self.policy).arrivals.prev["f"]
                observe(self.policy, board(depth=floor[1], turn=snapshot.turn - 5),
                        reason=leave_reason)
                observe(self.policy, snapshot)
                self.assertEqual(lines(self.scratch.name)[-1]["end"], end)
                self.assertEqual(lines(self.scratch.name)[-1]["lr"], leave_reason)
        observe(self.policy, board(depth=57, turn=140, recalling=True), reason="return:recall")
        observe(self.policy, board(turn=150), reason="town:arrive")
        last = lines(self.scratch.name)[-1]
        self.assertEqual((last["d"], last["how"], last["end"], last["lr"]),
                         (57, "stairs_up", "recall", "return:recall"))

    def test_a_shallow_floor_has_no_line(self):
        observe(self.policy, board(depth=49, turn=10))
        observe(self.policy, board(depth=50, turn=20))
        observe(self.policy, board(depth=49, turn=30))
        (line,) = lines(self.scratch.name)
        self.assertEqual((line["d"], line["how"], line["end"]), (50, "stairs_down", "stairs_up"))

    def test_a_death_closes_the_line(self):
        observe(self.policy, board(depth=90, turn=10))
        observe(self.policy, board(depth=90, turn=20, hp=40), reason="emergency:teleport")
        life_records.write_end(self.policy, board(depth=90, turn=25, hp=-3), "death", 5.0)
        (line,) = lines(self.scratch.name)
        self.assertEqual((line["end"], line["lr"], line["lt"], line["gt"], line["mh"]),
                         ("death", "emergency:teleport", 25, 15, 0.0))

    def test_destruction_uses_count_as_escapes(self):
        memory = destruction_use.Memory()
        setattr(self.policy, destruction_use.MEMORY, memory)
        used = board(depth=70, turn=10)
        memory.pending = (used.floor_key, used.turn, used.player.position)
        observe(self.policy, used, reason="emergency:destruction")
        observe(self.policy, board(depth=71, turn=20))
        self.assertEqual(lines(self.scratch.name)[0]["esc"], {"destruction": 1})


class RestartTest(_Scratch):
    def restart(self):
        """A new process: the summary written at the exit, a new policy restored from it."""
        life_records.at_exit(self.policy, "deploy", 0.0)
        self.policy = recorded_policy(self.scratch.name)
        life_records.restore(self.policy)

    def test_the_open_line_goes_on_after_a_restart(self):
        observe(self.policy, board(turn=10, recalling=True), reason="town:wait")
        observe(self.policy, board(depth=88, turn=20, hp=300), reason="explore", key="a")
        observe(self.policy, board(depth=88, turn=30), reason="explore", key="b")
        self.restart()
        self.assertEqual(life_records.state(self.policy).arrivals.open["dec"], 2)
        observe(self.policy, board(depth=88, turn=40), reason="explore", key="c")
        observe(self.policy, board(depth=88, turn=50), reason="up", key="<")
        observe(self.policy, board(depth=87, turn=60), reason="explore")
        first, second = lines(self.scratch.name)[0], life_records.state(self.policy).arrivals.open
        self.assertEqual((first["how"], first["dec"], first["end"], first["lr"], first["gt"]),
                         ("recall", 4, "stairs_up", "up", 30))
        self.assertEqual([row[1] for row in first["fd"]], ["a", "b", "c"])
        self.assertEqual(first["mh"], 0.6)
        self.assertEqual(second["how"], "stairs_up")
        self.assertEqual(life_records.state(self.policy).arrivals.count, 2)

    def test_a_restart_on_another_floor_is_a_gap(self):
        observe(self.policy, board(depth=88, turn=20))
        self.restart()
        observe(self.policy, board(depth=89, turn=90))
        (line,) = lines(self.scratch.name)
        self.assertEqual(line["end"], "gap")
        self.assertEqual(life_records.state(self.policy).arrivals.open["how"], "unknown")

    def test_the_speed_items_held_are_not_seen_anew(self):
        boots = item("Boots of Speed", BOOTS, 6, pval=10, speed=True)
        observe(self.policy, board(turn=10, equipment=[boots]))
        self.restart()
        observe(self.policy, board(turn=20, equipment=[boots]))
        self.assertEqual([line["src"] for line in lines(self.scratch.name, speed_item_record.FILE)],
                         ["initial"])


class RecordOnlyTest(_Scratch):
    def test_a_failing_record_is_counted_not_raised(self):
        with mock.patch.object(arrival_record.Arrivals, "note", side_effect=RuntimeError("x")):
            observe(self.policy, board(depth=80, turn=10))
            observe(self.policy, board(depth=80, turn=20))
        life = life_records.state(self.policy)
        self.assertEqual(life.record_errors, {"arrivals": 2})
        self.assertEqual(life.bands["80-98"]["decisions"], 2)
        life_records.flush(self.policy)
        stored = json.loads((Path(self.scratch.name) / life_records.SUMMARY_FILE).read_text(
            encoding="utf-8"))
        self.assertEqual(stored["record_errors"], {"arrivals": 2})

    def test_no_decision_module_imports_them(self):
        names = {"arrival_record", "speed_item_record", "town_visit_record", "staff_loss_record"}
        allowed = {"life_records.py", "deep_exposure.py"} | {f"{name}.py" for name in names}
        importers = set()
        for path in (ROOT / "src" / "hengbot").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                found = ()
                if isinstance(node, ast.Import):
                    found = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    found = [node.module or ""] + [alias.name for alias in node.names]
                if any(name.split(".")[-1] in names for name in found):
                    importers.add(path.name)
        self.assertLessEqual(importers, allowed)

    def test_a_line_past_the_budget_drops_its_longest_fields(self):
        path = Path(self.scratch.name) / arrival_record.FILE
        with mock.patch.object(arrival_record, "SIZE_BUDGET_BYTES", 10):
            observe(self.policy, board(depth=80, turn=10))
            observe(self.policy, board(depth=81, turn=20))
            observe(self.policy, board(depth=82, turn=30))
        first, second = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertIn("fd", first)
        self.assertNotIn("fd", second)
        self.assertEqual(second["end"], "stairs_down")


class SpeedItemTest(_Scratch):
    def sources(self):
        return [(line["src"], line.get("n"), line["pv"], line["loc"])
                for line in lines(self.scratch.name, speed_item_record.FILE)]

    def test_initial_bought_worn_removed_home_picked_identified_gone(self):
        ring = item("Ring of Speed <+7>", RING, SV_SPEED, pval=7, speed=True)
        boots = item("Boots of Speed", BOOTS, 6, pval=10, speed=True)
        plain_boots = item("Boots", BOOTS, 6, pval=10)
        observe(self.policy, board(turn=1, equipment=[boots]))
        observe(self.policy, board(turn=2, equipment=[boots], inventory=[ring], store=6))
        observe(self.policy, board(turn=3, equipment=[boots, ring]))
        observe(self.policy, board(turn=4, equipment=[ring], inventory=[boots]))
        observe(self.policy, board(turn=5, equipment=[ring], store=STORE_HOME))
        observe(self.policy, board(turn=6, equipment=[ring], inventory=[boots], store=STORE_HOME))
        observe(self.policy, board(depth=60, turn=7, equipment=[ring], inventory=[boots, ring]))
        observe(self.policy, board(depth=60, turn=8, equipment=[ring],
                                   inventory=[boots, ring, plain_boots]))
        observe(self.policy, board(depth=60, turn=9, equipment=[ring],
                                   inventory=[boots, ring, boots]))
        self.assertEqual(self.sources(), [
            ("initial", "Boots of Speed", 10, "e"),
            ("bought", "Ring of Speed <+7>", 7, "p"),
            ("worn", "Ring of Speed <+7>", 7, "e"),
            ("removed", "Boots of Speed", 10, "p"),
            ("gone", "Boots of Speed", 10, "p"),
            ("home", "Boots of Speed", 10, "p"),
            ("picked", "Ring of Speed <+7>", 7, "p"),
            ("identified", "Boots of Speed", 10, "p"),
        ])
        gone = lines(self.scratch.name, speed_item_record.FILE)[4]
        self.assertEqual(gone["at"], STORE_HOME)
        self.assertEqual(lines(self.scratch.name, speed_item_record.FILE)[2]["sp"], 0)

    def test_an_unknown_ring_of_speed_counts(self):
        ring = item("Ring of Speed", RING, SV_SPEED, pval=0)
        observe(self.policy, board(depth=60, turn=1))
        observe(self.policy, board(depth=60, turn=2, inventory=[ring]))
        self.assertEqual(self.sources(), [("picked", "Ring of Speed", 0, "p")])


class TownTimeTest(_Scratch):
    def test_families_visits_finale_wait_and_restore_mana(self):
        potion = lambda count: item("Restore Mana", TVAL_POTION, SV_POTION_RESTORE_MANA,
                                    count=count)
        with mock.patch.object(town_visit_record, "finale_wait",
                               side_effect=lambda policy, snapshot: snapshot.turn >= 30):
            observe(self.policy, board(depth=95, turn=1), now=0.0)
            observe(self.policy, board(turn=10, inventory=[potion(2)]), reason="town:shop:buy",
                    now=100.0)
            observe(self.policy, board(turn=20, inventory=[potion(5)], store=5),
                    reason="town:shop:buy:potion", now=110.0)
            observe(self.policy, board(turn=30, inventory=[potion(6)], store=STORE_HOME),
                    reason="home:take", now=115.0)
            observe(self.policy, board(turn=40, inventory=[potion(6)]), reason="town:read-recall",
                    now=125.0)
            observe(self.policy, board(depth=95, turn=50), now=126.0)
            observe(self.policy, board(turn=60), reason="town:shop", now=200.0)
            observe(self.policy, board(depth=95, turn=70), now=203.0)
        town = life_records.state(self.policy).town_time.as_record()
        self.assertEqual(town["families"], {"town:shop": [3, 18.0], "home:take": [1, 10.0],
                                            "town:read-recall": [1, 1.0]})
        self.assertEqual((town["visits"], town["seconds"], town["visit_seconds"]),
                         (2, 29.0, [26.0, 3.0]))
        self.assertEqual(town["stats"], {"median": 14.5, "mean": 14.5})
        self.assertEqual(town["finale_wait"], [2, 14.0])
        self.assertEqual(town["restore_mana"], {"3": 1, "0": 1})

    def test_the_finale_wait_is_the_heartbeat_reading(self):
        snapshot = board(turn=1, recall_depth=95)
        with mock.patch("hengbot.angband_finale.preparing", return_value=True), \
                mock.patch.object(life_records, "finale_unmet", return_value=["owned:x 1/2"]):
            self.assertTrue(town_visit_record.finale_wait(self.policy, snapshot))
            self.assertFalse(town_visit_record.finale_wait(self.policy, board(turn=1,
                                                                              recall_depth=94)))
        with mock.patch("hengbot.angband_finale.preparing", return_value=True), \
                mock.patch.object(life_records, "finale_unmet", return_value=[]):
            self.assertFalse(town_visit_record.finale_wait(self.policy, snapshot))


class HeartbeatTest(_Scratch):
    def test_the_current_block_carries_the_arrivals_and_true_failures(self):
        memory = destruction_use.Memory()
        setattr(self.policy, destruction_use.MEMORY, memory)
        self.policy._missing_required_abilities = lambda snapshot, depth: frozenset()
        used = board(depth=80, turn=10)
        memory.pending = (used.floor_key, used.turn, used.player.position)
        observe(self.policy, used, reason="emergency:destruction")
        failed = board(depth=80, turn=20, messages=sorted(destruction_use.CAST_FAILED)[:1])
        observe(self.policy, failed)
        observe(self.policy, failed)  # the same board decided again counts once
        block = life_records.current(self.policy, failed, 0.0)
        self.assertEqual(block["arrivals_50plus"], 1)
        self.assertEqual((block["last_arrival"]["d"], block["last_arrival"]["how"]), (80, "unknown"))
        self.assertEqual(block["destruction_cast_failed"], 1)


class ReportTest(unittest.TestCase):
    def test_the_tables(self):
        with TemporaryDirectory() as directory:
            life = Path(directory) / "life-001" / "jsonlog"
            life.mkdir(parents=True)
            rows = [
                {"d": 85, "dg": 1, "lv": 40, "mhp": 650, "sp": 2, "cs": 12, "how": "recall",
                 "h": {"v": 1, "s": 0, "aw": True, "t1": True}, "gt": 300, "end": "death"},
                {"d": 85, "dg": 1, "lv": 48, "mhp": 1100, "sp": 25, "cs": 35, "how": "recall",
                 "h": {"v": 0, "s": 0}, "gt": 9000, "end": "recall"},
                {"d": 60, "dg": 1, "lv": 30, "mhp": 400, "sp": 0, "cs": 0, "how": "stairs_down",
                 "h": {}, "gt": 50, "end": "stairs_down"},
            ]
            (life / arrival_report.FILE).write_text(
                "".join(json.dumps(row) + "\n" for row in rows) + "not json\n", encoding="utf-8")
            lines_ = arrival_report.read([directory], min_depth=80)
            self.assertEqual(len(lines_), 2)
            self.assertEqual(arrival_report.table(lines_, arrival_report.SPLITS["level"]),
                             [("Lv39-41", 1, 1, 100.0, 300, None),
                              ("Lv48+", 1, 0, 0.0, None, 9000)])
            self.assertEqual([row[0] for row in arrival_report.table(
                lines_, arrival_report.SPLITS["first-decision threat"])], ["T1", "none"])
            text = arrival_report.render(lines_)
            self.assertIn("arrivals 2, deaths 1, lives 1", text)
            self.assertIn("by permanent speed:", text)


if __name__ == "__main__":
    unittest.main()
