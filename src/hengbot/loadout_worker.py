"""The equipment search computed ahead, in a separate process, while the character explores.

Owner, twice (2026-11-24 08:04 「探索に時間がかかるようなら、準備の探索中に裏で走らせておいて要件を満たす
組み合わせができたら記憶するなど、工夫を考えて」; 2026-12-17 21:45 「装備組み合わせの計算に時間が
かかるのであれば、探索中に計算を事前に走らせておくなど工夫すること。この指示は二度目。」).

``BackgroundLoadoutSearch`` (the CLI's, beside the save archive's coordinator) watches the dungeon
boards.  At the departure (the first board out of town, the gear just settled) and whenever an
input of the next town search changes (``job_fingerprint``: a piece picked up or identified, the
level, the calibration, the absorbed powers, the ammunition's kinds, the depths reached, the
finale's preparation), the next town visit's searches are composed as plain data
(``compose_jobs``, the policy's own town search code under the CLI's observer scope so nothing of
the policy changes) and run here, in ``python -m hengbot.loadout_worker``:

- the board only marks the composition due (``observe``: a tuple of ids and numbers); the
  composition runs in ``poll``, which the CLI calls after the key is sent, never inside a
  decision;
- one worker at a time over every bot of the host (``HostLock``: a kernel lock on a file in the
  soak directory, taken by the worker itself without waiting; the kernel drops it when the worker
  exits, however it exits, so no lock outlives its holder and no one waits on it), one job at a
  time per bot, a newer job of a mode replacing the waiting one;
- at the lowest priority (nice 19 and SCHED_IDLE where the host has it; the idle class on
  Windows), with an address-space guard, and without the town's time limits
  (``WORKER_SEARCH_SECONDS``);
- the worker writes its complete answers to its result file (loadout_memory entries, whole files
  only); the coordinator copies them into the life's memory file (loadout_memory ``MEMORY_FILE``);
- a worker that fails, or runs past ``WORKER_TIMEOUT_SECONDS``, is stopped (its own process, by
  its handle) and its job is not run again; after ``MAX_FAILURES`` failures the process runs no
  more workers.  A worker that found the lock taken (``LOCK_BUSY_EXIT``) is no failure: its job
  waits ``LOCK_RETRY_SECONDS``.  The town never waits for a worker: it reads the memory or
  searches as before.
- the worker ends with the bot: it watches its parent and leaves when the parent is gone, and
  the coordinator stops it when the CLI ends (``close``).  Nothing restarts a worker; a killed
  bot loses only the search under way.

The heartbeat's seconds (``STATS_FILE``): the town's equipment-search seconds of this process,
the worker's seconds, jobs, failures and its peak memory.
"""

from __future__ import annotations

import json
import os
import pickle
import subprocess
import sys
import threading
import time
from pathlib import Path

from hengbot import best_case_gear, loadout_memory
from hengbot.loadout_memory import SearchMemory, store_entries

JOB_FILE = "loadout-worker-job.pkl"
RESULT_FILE = "loadout-worker-result.pkl"
WORKER_STATS_FILE = "loadout-worker-stats.json"
LOCK_FILE = "loadout-worker.lock"
LOCK_ENV = "HENGBOT_LOADOUT_WORKER_LOCK"
ENABLE_ENV = "HENGBOT_BACKGROUND_SEARCH"
# The background search's own limit: the inline search's 30 s closure and 8 s finale caps do
# not hold here (finale-int-drain-1217 grew the finale search to 16 s on its test).
WORKER_SEARCH_SECONDS = 600.0
# A worker still running past this is stopped and its job dropped.
WORKER_TIMEOUT_SECONDS = 900.0
# After this many failed workers the process starts no more (no retry loop).
MAX_FAILURES = 3
# The worker's exit when another bot's worker holds the host's lock (EX_TEMPFAIL).
LOCK_BUSY_EXIT = 75
# A job is composed at most this often while the inputs keep changing (a pickup burst).
COMPOSE_INTERVAL_SECONDS = 10.0
# The worker checks its parent this often.
PARENT_CHECK_SECONDS = 2.0
# The lock is tried again this often while another bot's worker holds it.
LOCK_RETRY_SECONDS = 15.0
# The worker's address space on POSIX: a guard against a runaway, far above the measured peak
# (reported in the heartbeat's ``worker_peak_rss_kb``); a search past it fails with MemoryError
# and its job is dropped.
WORKER_ADDRESS_SPACE_BYTES = 1024 * 1024 * 1024


def enabled() -> bool:
    """The background search runs unless ``HENGBOT_BACKGROUND_SEARCH=0`` (the tests' default,
    tests/__init__.py)."""
    return os.environ.get(ENABLE_ENV, "1").strip() not in {"0", "off", "false"}


def default_lock_path(runtime: Path) -> Path:
    """The host's lock: ``$HENGBOT_LOADOUT_WORKER_LOCK``, else the soak directory of a life's
    ``<soak>/<instance>/life-NNN/jsonlog`` (one lock over every bot of the host), else beside
    the runtime files."""
    configured = os.environ.get(LOCK_ENV, "").strip()
    if configured:
        return Path(configured)
    resolved = runtime.resolve()
    parents = resolved.parents
    if len(parents) >= 3 and parents[0].name.startswith("life-"):
        return parents[2] / LOCK_FILE
    return resolved / LOCK_FILE


# --- process helpers ------------------------------------------------------------------------

def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def peak_rss_kb() -> int:
    """This process's peak resident memory (KB)."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        query = kernel32.K32GetProcessMemoryInfo
        query.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
        query.restype = wintypes.BOOL
        if query(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return int(counters.PeakWorkingSetSize // 1024)
        return 0
    import resource
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def _lowest_priority() -> None:
    """nice 19, and SCHED_IDLE where there is one (below every nice-19 bot's decisions)."""
    if os.name == "nt":
        return  # the coordinator starts it in the idle priority class
    try:
        os.nice(19 - os.nice(0))
    except OSError:
        pass
    try:
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    except (AttributeError, OSError):
        pass
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS,
                           (WORKER_ADDRESS_SPACE_BYTES, WORKER_ADDRESS_SPACE_BYTES))
    except (ImportError, ValueError, OSError):
        pass


def _watch_parent(parent: int) -> None:
    """Leave when the bot that started this worker is gone (no orphan)."""
    def watch():
        while True:
            time.sleep(PARENT_CHECK_SECONDS)
            if (os.name != "nt" and os.getppid() != parent) or not pid_alive(parent):
                os._exit(3)
    threading.Thread(target=watch, daemon=True, name="loadout-worker-parent").start()


def _hard_deadline(seconds: float) -> None:
    timer = threading.Timer(seconds, lambda: os._exit(4))
    timer.daemon = True
    timer.start()


class HostLock:
    """One worker over every bot of the host: a kernel lock on ``path`` (``flock`` on POSIX, a
    byte-range lock on Windows), never waited for.

    The kernel releases it when the holding process exits, by any way (a crash, a kill, the
    parent watch): no lock outlives its holder, so none goes stale and nothing can wait on a dead
    one.  The file itself is left in place; its content is only the holder's pid, for a reader."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fd: int | None = None

    def try_acquire(self) -> bool:
        if self._fd is not None:
            return True
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o664)
        except OSError:
            return False
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        try:
            # Past the locked byte on Windows, so the pid never touches the lock's range.
            os.lseek(fd, 1, os.SEEK_SET)
            os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        except OSError:
            pass
        return True

    def free(self) -> bool:
        """Whether no process holds the lock now (taken and given back at once)."""
        if not self.try_acquire():
            return False
        self.release()
        return True

    def release(self) -> None:
        fd, self._fd = self._fd, None
        if fd is None:
            return
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        os.close(fd)


# --- the worker -----------------------------------------------------------------------------

class WorkerMemory(SearchMemory):
    """The worker's memory: it answers nothing (the search runs whole) and writes the complete
    answer the search remembers into the result file."""

    def __init__(self, path: Path, mode: str) -> None:
        super().__init__(path)
        self.mode = mode
        self.started = time.monotonic()

    def exact(self, key, parts, mode, items):
        self.key, self.parts = key, dict(parts)
        return None, None

    def remember(self, key, mode, result, *, complete, seconds, report, source="worker"):
        super().remember(key, mode, result, complete=complete,
                         seconds=time.monotonic() - self.started, report=report,
                         source="worker")


def run_job(job_path: Path, result_path: Path) -> int:
    """The worker's body: one job file in, the memory entry out.  The knowledge's digest is
    computed here from the job's own knowledge (the key never trusts a digest it was given)."""
    from hengbot.warrior_optimization import prepare_warrior_optimization
    started = time.monotonic()
    job = pickle.loads(job_path.read_bytes())
    if job["mode"] == best_case_gear.MODE:
        answer = best_case_gear.judge_owing_job(job, WORKER_SEARCH_SECONDS)
        best_case_gear.write_answer(result_path, answer)
        _write_stats(result_path, job, None, started, answer["complete"])
        return 0
    memory = WorkerMemory(result_path, job["mode"])
    prepare_warrior_optimization(
        job["snapshot"], job["items"], job["knowledge"], **job["inputs"],
        search_memory=memory, knowledge_key=None,
        timeout_seconds=WORKER_SEARCH_SECONDS, closure_time_cap=WORKER_SEARCH_SECONDS,
        finale_search_seconds=WORKER_SEARCH_SECONDS)
    _write_stats(result_path, job, memory.key, started, memory.complete)
    return 0


def _write_stats(result_path: Path, job: dict, key, started: float, complete) -> None:
    stats = {"job": job.get("job_id"), "mode": job["mode"], "key": key,
             "seconds": round(time.monotonic() - started, 3), "peak_rss_kb": peak_rss_kb(),
             "complete": complete}
    loadout_memory.write_atomic(result_path.with_name(WORKER_STATS_FILE),
                                json.dumps(stats).encode("utf-8"))


def main(argv: list[str]) -> int:
    job_path, result_path, parent, lock_path = (
        Path(argv[0]), Path(argv[1]), int(argv[2]), Path(argv[3]))
    lock = HostLock(lock_path)
    if not lock.try_acquire():
        return LOCK_BUSY_EXIT
    _lowest_priority()
    _watch_parent(parent)
    _hard_deadline(WORKER_TIMEOUT_SECONDS)
    return run_job(job_path, result_path)


# --- the coordinator ------------------------------------------------------------------------

# The town's answers the dungeon board cannot give (destination_band_floor and depth_gap_gear
# answer only in town; haste_sustain reads the town's doses): the last town search's.
TOWN_ANSWERED_INPUTS = ("destination_floor", "gate_floor", "haste_sustained")


# Why the last compositions made no job (the heartbeat's ``compose_skipped``).
COMPOSE_SKIPS: dict[str, int] = {}


def _skip(reason: str) -> list:
    COMPOSE_SKIPS[reason] = COMPOSE_SKIPS.get(reason, 0) + 1
    return []


def _stale_reason(policy, snapshot) -> str:
    calibration = getattr(policy, "_character_calibration", None)
    if calibration is None:
        return "none"
    try:
        return str(calibration.stale_reason(
            snapshot.player, policy._current_pinned_identities(snapshot),
            mutation_signature=policy._mutation_signature))
    except Exception as exc:  # a diagnosis only
        return type(exc).__name__


def compose_jobs(policy, snapshot) -> list[dict]:
    """The next town visit's searches as plain data, from the policy's own town search code
    (policy_equipment ``_collect_equipment_candidates`` and ``_equipment_optimizer_inputs``) on
    this dungeon board.  The caller runs it as an observer (cli ``_PolicyObserverScope``):
    nothing it touches stays.

    ``ordinary``: the search the visit's first decision runs (its finale order and cap as now).
    ``finale``: while the finale is prepared (angband_finale ``preparing``, 95F on) and the
    ordinary one is not already in the finale's order, the finale's read-only search
    (feasibility and the owned best: ``finale=True, cap_lifted=True``)."""
    import hashlib
    from hengbot import angband_finale
    from hengbot.equipment_class_profile import EQUIPMENT_CLASS_PROFILES
    from hengbot.equipment_optimizer import current_loadout
    # The board as the town's search sees it: the protocol-3 ~f skill values are filled
    # inside choose_key only (without them the search answers skill-exp-unknown).
    snapshot = policy.with_known_skill_exp(snapshot)
    catalog = getattr(policy, "_equipment_catalog", None)
    if snapshot.player.class_id not in EQUIPMENT_CLASS_PROFILES or catalog is None:
        return _skip("no-profile")
    if not catalog.home_scan_complete:
        return _skip("home-scan-incomplete")
    calibration = policy._validated_character_calibration(snapshot)
    if calibration is None:
        return _skip("calibration:" + str(getattr(policy, "_calibration_unavailable_reason", None)
                                          or _stale_reason(policy, snapshot)))
    candidates = policy._collect_equipment_candidates(
        snapshot, None, calibration, current_loadout(catalog.items))
    inputs = policy._equipment_optimizer_inputs(snapshot, candidates, calibration)
    inputs.pop("evaluator_cache", None)
    inputs.pop("loadout_report_path", None)
    town = getattr(policy, "_equipment_shelf_search", None)
    if town is not None and isinstance(town[4], dict):
        for name in TOWN_ANSWERED_INPUTS:
            inputs[name] = town[4].get(name, inputs.get(name))
    base = {"snapshot": snapshot, "items": tuple(candidates.search_catalog),
            "knowledge": dict(policy._monrace_knowledge)}
    finale_order = policy._angband_finale_order()
    modes = [("ordinary", {"finale": finale_order, "cap_lifted": angband_finale.lifted(policy)})]
    if angband_finale.preparing(snapshot) and finale_order is not True:
        modes.append(("finale", {"finale": True, "cap_lifted": True}))
    extra = {}
    if best_case_gear.judgement_due(policy, base["items"]):
        # The pieces owing their *Identify*, judged by their best case (coordinator 2026-12-25).
        modes.append((best_case_gear.MODE, {}))
        extra = {"finale_orders": best_case_gear.finale_orders(snapshot)}
    jobs = []
    for mode, finale_inputs in modes:
        job_inputs = {**inputs, **finale_inputs}
        identity = hashlib.sha256(pickle.dumps(
            (mode, tuple(sorted(item.id for item in base["items"])),
             sorted((name, repr(value)) for name, value in job_inputs.items())),
            protocol=pickle.HIGHEST_PROTOCOL)).hexdigest()
        jobs.append({**base, "mode": mode, "inputs": job_inputs, "identity": identity,
                     **(extra if mode == best_case_gear.MODE else {})})
    return jobs


def job_fingerprint(policy, snapshot) -> tuple:
    """What changes the next town search's inputs in the dungeon, cheaply read each board: the
    owned pieces (their ids carry their identity, so a pickup, a loss and an identification
    change it), the level, the calibration, the absorbed powers, the ammunition's kinds, the
    depths reached, the finale's preparation."""
    catalog = getattr(policy, "_equipment_catalog", None)
    items = tuple(sorted(item.id for item in catalog.items)) if catalog is not None else ()
    from hengbot import angband_finale
    from hengbot.me_loadout_offense import held_magic_eater_powers
    return (
        items,
        getattr(catalog, "home_scan_complete", None),
        snapshot.player.level,
        getattr(policy, "_character_calibration", None),
        held_magic_eater_powers(getattr(policy, "_me_device_lists", None)),
        tuple(sorted({item.tval for item in snapshot.inventory if item.is_ammo})),
        tuple(sorted(getattr(snapshot, "dungeon_recall_depths", {}).items())),
        bool(angband_finale.preparing(snapshot)),
    )


class BackgroundLoadoutSearch:
    """The CLI's side: compose jobs in the dungeon, run one worker at a time, keep its answers.

    ``compose(policy, snapshot)`` returns the jobs (``compose_jobs`` under the CLI's observer
    scope); ``spawn`` starts a worker (tests replace both)."""

    def __init__(self, runtime: Path, *, lock_path: Path | None = None, compose=None,
                 spawn=None, clock=time.monotonic, log=None) -> None:
        self.runtime = runtime
        self.memory_path = runtime / loadout_memory.MEMORY_FILE
        self.job_path = runtime / JOB_FILE
        self.result_path = runtime / RESULT_FILE
        self.stats_path = runtime / loadout_memory.STATS_FILE
        self.lock = HostLock(lock_path or default_lock_path(runtime))
        self.compose = compose
        self.spawn = spawn or self._spawn
        self.clock = clock
        self.log = log or (lambda message: print(message, file=sys.stderr, flush=True))
        self.process = None
        self.running_job: dict | None = None
        self.started_at = 0.0
        self.pending: dict[str, dict] = {}
        self.fingerprint = None
        self.composed_at = None
        self.due: tuple | None = None
        self.lock_tried_at = None
        self.failures = 0
        self.failed_jobs: set = set()
        self.in_town = True
        self.stats = {"worker_seconds": 0.0, "worker_jobs": 0, "worker_failures": 0,
                      "worker_peak_rss_kb": 0, "worker_complete": 0, "worker_lock_busy": 0,
                      "compose_seconds": 0.0, "composed": 0}
        self.written_stats = None
        self.next_job_id = 1

    # The decision loop's call, once per board, inside the decision: cheap reads only.
    def observe(self, policy, snapshot) -> None:
        try:
            self._observe(policy, snapshot)
        except Exception as exc:  # the decision loop never fails for the background search
            self.log(f"background loadout search: {type(exc).__name__}: {exc}")

    def _observe(self, policy, snapshot) -> None:
        self.in_town = bool(getattr(snapshot, "in_town", False))
        if self.in_town:
            # The next board out of town is the departure: compose then.
            self.fingerprint, self.due = None, None
            return
        if self.failures >= MAX_FAILURES or self.compose is None:
            return
        fingerprint = job_fingerprint(policy, snapshot)
        if fingerprint == self.fingerprint:
            return
        now = self.clock()
        if (self.fingerprint is not None and self.composed_at is not None
                and now - self.composed_at < COMPOSE_INTERVAL_SECONDS):
            return
        self.fingerprint, self.composed_at = fingerprint, now
        self.due = (policy, snapshot)

    def submit(self, job: dict) -> None:
        """A newer job of a mode replaces the waiting one; the running one runs on."""
        job_id = job.get("identity")
        if job_id is not None and job_id in self.failed_jobs:
            return
        if (self.running_job is not None and job_id is not None
                and self.running_job.get("identity") == job_id):
            return
        self.pending[job["mode"]] = job

    # The loop's call after the key is sent (and while it waits for the game's answer).
    def poll(self) -> None:
        try:
            self._poll()
        except Exception as exc:
            self.log(f"background loadout search: {type(exc).__name__}: {exc}")

    def _poll(self) -> None:
        """Compose a due job, reap a finished or hung worker, keep its answers, start the next."""
        if self.due is not None:
            policy, snapshot = self.due
            self.due = None
            started = time.perf_counter()
            for job in self.compose(policy, snapshot) or ():
                self.submit(job)
            self.stats["compose_seconds"] = round(
                self.stats["compose_seconds"] + time.perf_counter() - started, 3)
            self.stats["composed"] += 1
        if self.process is not None:
            code = self.process.poll()
            if code is None and self.clock() - self.started_at > WORKER_TIMEOUT_SECONDS:
                self.process.kill()
                self.process.wait()
                code = -9
            if code is not None:
                self._finish(code)
        if (self.process is None and self.pending and not self.in_town
                and self.failures < MAX_FAILURES):
            self._start_next()
        self._write_stats()

    def _start_next(self) -> None:
        now = self.clock()
        if self.lock_tried_at is not None and now - self.lock_tried_at < LOCK_RETRY_SECONDS:
            return
        self.lock_tried_at = now
        if not self.lock.free():
            return   # another bot's worker runs: try again later, start nothing
        self.lock_tried_at = None
        mode = "ordinary" if "ordinary" in self.pending else next(iter(self.pending))
        job = self.pending.pop(mode)
        job["job_id"] = self.next_job_id
        self.next_job_id += 1
        try:
            self.result_path.unlink(missing_ok=True)
            self.result_path.with_name(WORKER_STATS_FILE).unlink(missing_ok=True)
            loadout_memory.write_atomic(self.job_path, pickle.dumps(
                {key: value for key, value in job.items() if key != "identity"},
                protocol=pickle.HIGHEST_PROTOCOL))
            self.process = self.spawn(self.job_path, self.result_path)
        except Exception as exc:
            self._fail(job, f"start: {type(exc).__name__}: {exc}")
            return
        self.running_job, self.started_at = job, self.clock()

    def _spawn(self, job_path: Path, result_path: Path):
        creation = 0x00000040 if os.name == "nt" else 0  # IDLE_PRIORITY_CLASS
        # The worker imports this very package (its code digest is in the key either way).
        package_root = str(Path(__file__).resolve().parent.parent)
        environment = dict(os.environ)
        environment["PYTHONPATH"] = os.pathsep.join(
            [package_root, *filter(None, [environment.get("PYTHONPATH")])])
        with (self.runtime / "loadout-worker-stderr.log").open("ab") as stderr:
            return subprocess.Popen(
                [sys.executable, "-m", "hengbot.loadout_worker", str(job_path),
                 str(result_path), str(os.getpid()), str(self.lock.path)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=stderr,
                env=environment, creationflags=creation, close_fds=True)

    def _finish(self, code: int) -> None:
        job, self.process, self.running_job = self.running_job, None, None
        if code == LOCK_BUSY_EXIT:
            # Another bot's worker took the lock first: not a failure, the job waits its turn
            # (unless a newer one of its mode came meanwhile).
            self.stats["worker_lock_busy"] += 1
            if job is not None:
                self.pending.setdefault(job["mode"], job)
            self.lock_tried_at = self.clock()
            return
        try:
            stats = json.loads(self.result_path.with_name(WORKER_STATS_FILE)
                               .read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stats = None
        if code != 0 or stats is None:
            self._fail(job, f"exit {code}")
            return
        if job["mode"] == best_case_gear.MODE:
            if stats.get("complete"):
                os.replace(self.result_path, self.memory_path.with_name(best_case_gear.FILE))
            elif job.get("identity") is not None:
                # Cut by its time: the same field would be cut again.
                self.failed_jobs.add(job["identity"])
        else:
            store_entries(self.memory_path, loadout_memory.read_entries(self.result_path))
        self.stats["worker_seconds"] = round(self.stats["worker_seconds"] + stats["seconds"], 3)
        self.stats["worker_jobs"] += 1
        self.stats["worker_complete"] += bool(stats.get("complete"))
        self.stats["worker_peak_rss_kb"] = max(self.stats["worker_peak_rss_kb"],
                                               int(stats.get("peak_rss_kb") or 0))

    def _fail(self, job, why: str) -> None:
        self.failures += 1
        self.stats["worker_failures"] += 1
        if job is not None and job.get("identity") is not None:
            self.failed_jobs.add(job["identity"])
        self.log(f"background loadout search: worker failed ({why}); "
                 f"{self.failures} of {MAX_FAILURES}")

    def _write_stats(self) -> None:
        stats = {**self.stats, "compose_skipped": dict(COMPOSE_SKIPS), **{f"town_{name}": value for name, value in
                                  loadout_memory.town_search_totals().items()}}
        if stats == self.written_stats:
            return
        self.written_stats = stats
        try:
            loadout_memory.write_atomic(self.stats_path, json.dumps(stats).encode("utf-8"))
        except OSError:
            pass

    def close(self) -> None:
        """The CLI ends: its worker ends with it."""
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        self.process = None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
