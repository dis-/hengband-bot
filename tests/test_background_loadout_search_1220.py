"""background-loadout-search-1220: the town's equipment search computed ahead and remembered.

Owner, twice (2026-11-24 08:04 「探索に時間がかかるようなら、準備の探索中に裏で走らせておいて要件を満たす
組み合わせができたら記憶するなど、工夫を考えて」; 2026-12-17 21:45 「装備組み合わせの計算に時間が
かかるのであれば、探索中に計算を事前に走らせておくなど工夫すること。この指示は二度目。」).

The recorded board is the dual-wield fixture's (scripts/inspect_dualwield_recorded.py: a real
catalogue, calibration and 20F encounter pool).  The memory's answers go through the real entry
(``prepare_warrior_optimization``); the coordinator's process rules use a fake process except
``RealWorkerTest``, which starts real workers one after another on the same board and waits for
each (the test process computes nothing meanwhile).
"""

import tests  # noqa: F401 -- isolate runtime paths

import json
import os
from pathlib import Path
import pickle
try:
    import resource
except ImportError:   # Windows: the Linux test below is skipped
    resource = None
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from inspect_dualwield_recorded import recorded_inputs
from hengbot import loadout_memory, loadout_worker
from hengbot.equipment_encounters import EncounterTarget
from hengbot.monrace_knowledge import MonraceKnowledge, MonsterBlow
from hengbot.warrior_optimization import WarriorEvaluatorCache, prepare_warrior_optimization


def _encounters(data):
    encounters = []
    for row in data["encounters"]:
        monster = dict(row["knowledge"])
        monster["flags"] = frozenset(monster["flags"])
        monster["abilities"] = frozenset(monster["abilities"])
        monster["blows"] = tuple(MonsterBlow(**b) for b in monster["blows"])
        encounters.append(EncounterTarget(row["race_id"], row["weight"],
                                          MonraceKnowledge(**monster)))
    return tuple(encounters)


class RecordedBoard:
    data, snapshot, items, calibration = recorded_inputs()
    encounters = _encounters(data)
    knowledge = {target.race_id: target.knowledge for target in encounters}

    @classmethod
    def prepare(cls, memory, items=None, report=None, **extra):
        extra.setdefault("timeout_seconds", 25)
        with patch("hengbot.warrior_optimization.normal_encounters",
                   return_value=cls.encounters):
            return prepare_warrior_optimization(
                cls.snapshot, cls.items if items is None else items, cls.knowledge,
                depth=None, home_scan_complete=True, calibration=cls.calibration,
                evaluator_cache=WarriorEvaluatorCache(), search_memory=memory,
                loadout_report_path=report, **extra)


def _same_answer(test, left, right):
    test.assertEqual(left.result.best.loadout, right.result.best.loadout)
    test.assertEqual(left.result.best.metrics, right.result.best.metrics)
    test.assertEqual(left.result.top_candidates, right.result.top_candidates)
    test.assertEqual(left.result.chosen_depth, right.result.chosen_depth)
    test.assertEqual(left.transaction, right.transaction)
    test.assertEqual(left.blockers, right.blockers)


class MemoryAnswerTest(unittest.TestCase):
    def test_answer_remembered_means_no_search_and_the_same_answer(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / loadout_memory.MEMORY_FILE
            report = Path(directory) / "loadout-report.jsonl"
            first_memory = loadout_memory.SearchMemory(path)
            searched = RecordedBoard.prepare(first_memory, report=report)
            self.assertEqual(first_memory.answer, loadout_memory.ANSWER_SEARCH)
            self.assertTrue(first_memory.complete)
            second_memory = loadout_memory.SearchMemory(path)
            with patch("hengbot.warrior_optimization.optimize_loadout",
                       side_effect=AssertionError("searched although remembered")), \
                    patch("hengbot.warrior_optimization.optimize_single_slot_closure",
                          side_effect=AssertionError("searched although remembered")):
                remembered = RecordedBoard.prepare(second_memory, report=report)
            self.assertEqual(second_memory.answer, loadout_memory.ANSWER_MEMORY)
            self.assertEqual(second_memory.key, first_memory.key)
            _same_answer(self, remembered, searched)
            # The remembered pieces are the reader's own catalogue objects.
            by_id = {item.id: item for item in RecordedBoard.items}
            for _, owned in remembered.result.best.loadout.slots:
                self.assertIs(owned, by_id[owned.id])
            rows = [json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([row["answer"] for row in rows], ["search", "memory"])
        self.assertEqual(rows[0]["candidates"], rows[1]["candidates"])
        self.assertTrue(rows[1]["complete"])

    def test_input_changed_means_the_inline_search_with_the_same_answer_as_before(self):
        plain_all = RecordedBoard.prepare(None)
        best_ids = plain_all.result.best.loadout.item_ids
        spare = next(item for item in RecordedBoard.items
                     if item.id not in best_ids and item.origin != "equipped")
        items = tuple(item for item in RecordedBoard.items if item is not spare)
        plain = RecordedBoard.prepare(None, items=items)
        with TemporaryDirectory() as directory:
            path = Path(directory) / loadout_memory.MEMORY_FILE
            RecordedBoard.prepare(loadout_memory.SearchMemory(path))
            memory = loadout_memory.SearchMemory(path)
            again = RecordedBoard.prepare(memory, items=items)
        self.assertEqual(memory.answer, loadout_memory.ANSWER_SEARCH)
        _same_answer(self, again, plain)

    def test_each_search_input_is_in_the_key(self):
        """A change of an input the search reads is another key, so no remembered answer of
        the old inputs can answer the new ones."""
        some_id = RecordedBoard.items[0].id
        # The exempt ids count only on a piece they keep from holding the search
        # (identification_incomplete_ids): the recorded unidentified グレート・アックス {高級品}.
        held_id = next(item.id for item in RecordedBoard.items
                       if item.identification_incomplete and not item.evaluable)
        changes = {
            "destination_floor": {"destination_floor": 40},
            "gate_floor": {"gate_floor": 81},
            "haste_sustained": {"haste_sustained": True},
            "has_destruction": {"has_destruction": True},
            "excluded": {"search_excluded_item_ids": frozenset({some_id})},
            "identification_exempt": {"identification_exempt_item_ids": frozenset({held_id})},
            "finale": {"finale": True},
            "cap_lifted": {"cap_lifted": True},
            "items": {"items": RecordedBoard.items[1:]},
        }
        keys = {}
        for name, extra in (("base", {}), *changes.items()):
            memory = loadout_memory.SearchMemory(None)
            with patch("hengbot.warrior_optimization.optimize_loadout",
                       side_effect=RuntimeError("key only")), \
                    patch("hengbot.warrior_optimization.optimize_single_slot_closure",
                          side_effect=RuntimeError("key only")), \
                    patch("hengbot.warrior_optimization.finale_seed_loadouts",
                          side_effect=RuntimeError("key only")):
                with self.assertRaises(RuntimeError):
                    RecordedBoard.prepare(memory, **extra)
            keys[name] = memory.key
        self.assertEqual(len(set(keys.values())), len(keys), keys)
        # The code itself: another build's answer is another key.
        this_build = loadout_memory.search_key({"x": 1})[0]
        with patch.object(loadout_memory, "CODE_DIGEST", "another-build"):
            self.assertNotEqual(loadout_memory.search_key({"x": 1})[0], this_build)

    def test_a_cut_search_is_never_remembered(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / loadout_memory.MEMORY_FILE
            memory = loadout_memory.SearchMemory(path)
            cut = RecordedBoard.prepare(memory, timeout_seconds=0)
            self.assertTrue(cut.result.timed_out)
            self.assertFalse(memory.complete)
            self.assertEqual(loadout_memory.read_entries(path), [])
            # The next search runs whole and answers as without a memory.
            again_memory = loadout_memory.SearchMemory(path)
            again = RecordedBoard.prepare(again_memory)
        self.assertEqual(again_memory.answer, loadout_memory.ANSWER_SEARCH)
        _same_answer(self, again, RecordedBoard.prepare(None))

    def test_partial_or_damaged_file_is_ignored(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / loadout_memory.MEMORY_FILE
            RecordedBoard.prepare(loadout_memory.SearchMemory(path))
            data = path.read_bytes()
            path.write_bytes(data[: len(data) // 2])
            self.assertEqual(loadout_memory.read_entries(path), [])
            memory = loadout_memory.SearchMemory(path)
            RecordedBoard.prepare(memory)
        self.assertEqual(memory.answer, loadout_memory.ANSWER_SEARCH)

    def test_a_missed_key_names_the_inputs_it_differs_in(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / loadout_memory.MEMORY_FILE
            worker = loadout_worker.WorkerMemory(path, "ordinary")
            RecordedBoard.prepare(worker)
            town = loadout_memory.SearchMemory(path)
            RecordedBoard.prepare(town, destination_floor=40)
        self.assertEqual(town.answer, loadout_memory.ANSWER_SEARCH)
        self.assertEqual(town.differs, ["destination_floor"])


class FakeProcess:
    def __init__(self, code=None):
        self.code = code
        self.killed = False

    def poll(self):
        return self.code

    def kill(self):
        self.killed = True
        self.code = -9

    def wait(self, timeout=None):
        return self.code


class CoordinatorTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.runtime = Path(self.directory.name)
        self.now = [0.0]
        self.spawned = []
        self.codes = []

    def tearDown(self):
        self.directory.cleanup()

    def coordinator(self, lock_path=None, compose=None):
        def spawn(job_path, result_path):
            process = FakeProcess(self.codes.pop(0) if self.codes else None)
            self.spawned.append(process)
            return process
        return loadout_worker.BackgroundLoadoutSearch(
            self.runtime, lock_path=lock_path or self.runtime / "lock", spawn=spawn,
            compose=compose, clock=lambda: self.now[0], log=lambda message: None)

    @staticmethod
    def job(identity, mode="ordinary"):
        return {"mode": mode, "identity": identity, "snapshot": None, "items": (),
                "knowledge": {}, "inputs": {}}

    def test_one_worker_at_a_time_and_newer_job_replaces_the_waiting_one(self):
        search = self.coordinator()
        search.in_town = False
        search.submit(self.job("a"))
        search.poll()
        self.assertEqual(len(self.spawned), 1)
        search.submit(self.job("b"))
        search.submit(self.job("c"))
        search.poll()
        self.assertEqual(len(self.spawned), 1)       # no second worker while one lives
        self.assertEqual(search.pending["ordinary"]["identity"], "c")
        search.close()
        self.assertTrue(self.spawned[0].killed)

    def test_no_worker_starts_while_another_bot_holds_the_host_lock(self):
        lock = self.runtime / "host.lock"
        other = loadout_worker.HostLock(lock)
        self.assertTrue(other.try_acquire())
        try:
            search = self.coordinator(lock_path=lock)
            search.in_town = False
            search.submit(self.job("a"))
            search.poll()
            self.assertEqual(self.spawned, [])
        finally:
            other.release()
        search.poll()
        self.assertEqual(self.spawned, [])           # retried only after LOCK_RETRY_SECONDS
        self.now[0] += loadout_worker.LOCK_RETRY_SECONDS
        search.poll()
        self.assertEqual(len(self.spawned), 1)
        search.close()

    def test_a_worker_that_lost_the_lock_race_is_no_failure(self):
        self.codes = [loadout_worker.LOCK_BUSY_EXIT]
        search = self.coordinator()
        search.in_town = False
        search.submit(self.job("a"))
        search.poll()
        search.poll()
        self.assertEqual(search.failures, 0)
        self.assertEqual(search.pending["ordinary"]["identity"], "a")
        self.assertEqual(len(self.spawned), 1)
        self.now[0] += loadout_worker.LOCK_RETRY_SECONDS
        search.poll()
        self.assertEqual(len(self.spawned), 2)
        search.close()

    def test_failing_worker_is_not_retried_in_a_loop(self):
        self.codes = [1] * 100
        search = self.coordinator()
        search.in_town = False
        search.submit(self.job("a"))
        for _ in range(20):
            search.poll()
            self.now[0] += 60
            search.submit(self.job("a"))            # the same input: never again
        self.assertEqual(len(self.spawned), 1)
        for identity in ("b", "c", "d", "e", "f"):
            search.submit(self.job(identity))
            for _ in range(3):
                search.poll()
                self.now[0] += 60
        self.assertEqual(len(self.spawned), loadout_worker.MAX_FAILURES)
        self.assertEqual(search.stats["worker_failures"], loadout_worker.MAX_FAILURES)

    def test_hung_worker_is_stopped(self):
        search = self.coordinator()
        search.in_town = False
        search.submit(self.job("a"))
        search.poll()
        self.now[0] += loadout_worker.WORKER_TIMEOUT_SECONDS + 1
        search.poll()
        self.assertTrue(self.spawned[0].killed)
        self.assertEqual(search.failures, 1)
        self.assertIsNone(search.process)

    def test_the_board_only_marks_the_composition_due_the_poll_composes(self):
        composed = []
        search = self.coordinator(compose=lambda policy, snapshot: composed.append(1) or [])

        class Board:
            in_town = False
            inventory = ()
            dungeon_recall_depths = {}

            class player:
                level = 30

        with patch.object(loadout_worker, "job_fingerprint", return_value=("a",)):
            search.observe(object(), Board())
        self.assertEqual(composed, [])              # nothing heavy inside the decision
        search.poll()
        self.assertEqual(composed, [1])
        search.poll()
        self.assertEqual(composed, [1])

    def test_no_job_starts_in_town(self):
        search = self.coordinator()
        search.in_town = True
        search.submit(self.job("a"))
        search.poll()
        self.assertEqual(self.spawned, [])


def holder(lock):
    """The pid the lock's holder wrote past the locked byte (HostLock.try_acquire), or None."""
    try:
        with open(lock, "rb") as file:
            file.seek(1)
            return int(file.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


class RealWorkerTest(unittest.TestCase):
    """Real workers on the recorded board, one after another (two pythons: the test only
    waits): one that finds the host's lock held leaves at once; one killed mid-run leaves the
    lock free; one run to its end answers the town's key."""

    def run_worker(self, runtime, lock, *, kill_after=None):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(
            [str(Path(loadout_worker.__file__).parents[1]),
             *filter(None, [os.environ.get("PYTHONPATH")])]))
        process = subprocess.Popen(
            [sys.executable, "-m", "hengbot.loadout_worker", str(runtime / "job.pkl"),
             str(runtime / "result.pkl"), str(os.getpid()), str(lock)],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE)
        try:
            alive_at_kill = None
            if kill_after is not None:
                # Kill once the worker holds the lock (it writes its pid into the file after the
                # lock is taken), at most ``kill_after`` seconds after its start.
                deadline = time.monotonic() + kill_after
                while time.monotonic() < deadline and process.poll() is None:
                    if holder(lock) == process.pid:
                        break
                    time.sleep(0.05)
                alive_at_kill = process.poll() is None and holder(lock) == process.pid
                process.kill()
            _, stderr = process.communicate(timeout=600)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if kill_after is not None:
            # The kill must land on a live worker (holding the lock), not on one that ended.
            self.assertTrue(alive_at_kill, stderr[-2000:])
        return process.returncode, stderr

    def test_lock_busy_crash_and_answer(self):
        with TemporaryDirectory() as directory:
            runtime = Path(directory)
            lock = runtime / "host.lock"
            job = {"mode": "ordinary", "snapshot": RecordedBoard.snapshot,
                   "items": RecordedBoard.items, "knowledge": RecordedBoard.knowledge,
                   "inputs": {"depth": None, "home_scan_complete": True,
                              "calibration": RecordedBoard.calibration}}
            (runtime / "job.pkl").write_bytes(pickle.dumps(job))
            held = loadout_worker.HostLock(lock)
            self.assertTrue(held.try_acquire())
            code, _ = self.run_worker(runtime, lock)
            held.release()
            self.assertEqual(code, loadout_worker.LOCK_BUSY_EXIT)
            # Killed while it holds the lock: the kernel gives the lock back.
            code, _ = self.run_worker(runtime, lock, kill_after=30)
            self.assertNotEqual(code, 0)
            self.assertTrue(loadout_worker.HostLock(lock).free())
            started = time.monotonic()
            code, stderr = self.run_worker(runtime, lock)
            elapsed = time.monotonic() - started
            self.assertEqual(code, 0, stderr[-2000:])
            self.assertTrue(loadout_worker.HostLock(lock).free())
            entries = loadout_memory.read_entries(runtime / "result.pkl")
            stats = json.loads((runtime / loadout_worker.WORKER_STATS_FILE).read_text())
            # The town computes the same key on the same board (no encounter patch here or
            # there: the worker read the knowledge's own pool) and reads the answer.
            memory = loadout_memory.SearchMemory(runtime / "result.pkl")
            remembered = prepare_warrior_optimization(
                RecordedBoard.snapshot, RecordedBoard.items, RecordedBoard.knowledge,
                depth=None, home_scan_complete=True, calibration=RecordedBoard.calibration,
                search_memory=memory)
            searched = prepare_warrior_optimization(
                RecordedBoard.snapshot, RecordedBoard.items, RecordedBoard.knowledge,
                depth=None, home_scan_complete=True, calibration=RecordedBoard.calibration)
        self.assertEqual(len(entries), 1)
        self.assertTrue(entries[0].complete)
        self.assertEqual(entries[0].source, "worker")
        self.assertEqual(memory.answer, loadout_memory.ANSWER_MEMORY)
        _same_answer(self, remembered, searched)
        self.assertGreater(stats["peak_rss_kb"], 0)
        print(f"\nworker: {stats['seconds']} s search, {elapsed:.1f} s wall, "
              f"peak {stats['peak_rss_kb']} KB", file=sys.stderr)

    @unittest.skipUnless(sys.platform.startswith("linux"), "the server's scheduler and limits")
    def test_linux_idle_priority_memory_ceiling_and_parent_death(self):
        """On the server's kernel: the worker holding the lock runs at nice 19 in SCHED_IDLE
        under the address-space ceiling, and leaves when its parent (here a shell, standing for
        the bot) is gone; the kernel then gives the lock back.  One python besides the test's,
        which only waits.

        Hand-given (no recorded board): the job file is a FIFO no one writes, so the worker's
        search never starts and the worker stays busy (blocked reading its job) until something
        ends it.  A real job of the recorded board ends in about 5 s, before a parent's death
        could be told from the job's own end; this one can end only by the parent watch."""
        def alive(pid):
            try:
                state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
            except (OSError, IndexError):
                return False
            return state != "Z"

        with TemporaryDirectory() as directory:
            runtime = Path(directory)
            lock = runtime / "host.lock"
            os.mkfifo(runtime / "job.pkl")
            env = dict(os.environ, PYTHONPATH=os.pathsep.join(
                [str(Path(loadout_worker.__file__).parents[1]),
                 *filter(None, [os.environ.get("PYTHONPATH")])]))
            # The shell starts the worker with its own pid as the parent, prints the worker's
            # pid and waits on its stdin: closing it is the bot's death.
            shell = subprocess.Popen(
                ["sh", "-c", '"$0" -m hengbot.loadout_worker "$1" "$2" $$ "$3" '
                 '</dev/null >/dev/null 2>&1 & echo $!; read line',
                 sys.executable, str(runtime / "job.pkl"), str(runtime / "result.pkl"),
                 str(lock)],
                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            worker = int(shell.stdout.readline())
            try:
                deadline = time.monotonic() + 30
                seen = None
                while time.monotonic() < deadline and alive(worker):
                    if holder(lock) == worker:
                        seen = (os.sched_getscheduler(worker),
                                os.getpriority(os.PRIO_PROCESS, worker),
                                resource.prlimit(worker, resource.RLIMIT_AS))
                        if seen[0] == os.SCHED_IDLE:
                            break
                    time.sleep(0.05)
                self.assertTrue(alive(worker), "the worker left before the parent's death")
                self.assertEqual(seen, (os.SCHED_IDLE, 19,
                                        (loadout_worker.WORKER_ADDRESS_SPACE_BYTES,) * 2))
                shell.stdin.close()
                shell.stdout.close()
                shell.wait(timeout=10)
                gone_by = time.monotonic() + 3 * loadout_worker.PARENT_CHECK_SECONDS
                while time.monotonic() < gone_by and alive(worker):
                    time.sleep(0.1)
                self.assertFalse(alive(worker), "the worker outlived its parent")
                self.assertTrue(loadout_worker.HostLock(lock).free())
            finally:
                if alive(worker):
                    os.kill(worker, 9)
                if shell.poll() is None:
                    shell.kill()
                    shell.wait()


if __name__ == "__main__":
    unittest.main()
