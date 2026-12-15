"""The landing check: the blocking lints at zero, and no failure in the branch's own test modules.

Owner decision 2026-12-13 (「縮める」): a landing runs the branch's own test modules and the recent
(14 days) test modules that name a function the branch changed (ops/select_tests.py);
``tests/KNOWN_FAILURES.txt`` is frozen and not read.  A failing or erroring id of an own module stops
the landing (``FAIL: <id> [kind] (own)``).  A sibling's failure is printed as ``SIBLING-RED:`` and does
not stop it (coordinator 2026-12-13: with no baseline a red sibling is information for the reviewer;
blocking on it re-creates the "red on main" loop the owner asked to end).  The lints run by tier (``LINT_TIERS``): blocking ones stop the landing, report-only ones print
``LINT REPORT:`` lines, dropped ones do not run.

Everything runs in ``tree`` (a checkout of the commit being landed), with that tree's own
``scripts/*_lint.py`` and its test runner ``scripts/known_failures_check.py`` (``run_modules`` only).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

LINT_TIMEOUT = 900

BLOCK = 'block'
REPORT = 'report'
DROP = 'drop'
# Owner 2026-12-13 「縮める」 (DECISIONS.md, MAINTAINABILITY.md section 9).  Seconds are the
# 2026-12-10 dry landing's (one process each, serial).  A lint missing here blocks (a new lint is
# written for a reason) and is printed as unclassified, so the table gets its row.
LINT_TIERS: dict[str, tuple[str, str]] = {
    # -- block: an owner decision, or a class of defect that has bitten, behind a caller guard
    'affordability_lint': (BLOCK, 'rule 3 ratchet; n1-b life-424 walked 547 times on an unpaid Recall (11-29)'),
    'ammo_plan_lint': (BLOCK, 'owner 11-18 weak rounds are not ammunition; n1-c life-222 bought 99 of them'),
    'attack_time_lint': (BLOCK, 'owner 11-19 attack power per 10 game turns, one reader'),
    'class_literal_lint': (BLOCK, 'rule 1; the first Amberite rogue stopped and starved (11-26)'),
    'composed_key_lint': (BLOCK, 'caller guard: a trailing direction became a move (review 11-23 K4)'),
    'cross_rule_lint': (BLOCK, 'caller guard: cross-layer rules read at their registered point (11-15)'),
    'deep_admission_lint': (BLOCK, 'owner 11-18 no 50F+ without *Destruction*, one verdict'),
    'deep_t1_mover_lint': (BLOCK, 'n1-b life-424 loop stops at 77F/66F (12-01)'),
    'designed_stop_lint': (BLOCK, 'rule 2; named in 19 [Fix] commits'),
    'destruction_means_lint': (BLOCK, 'one fact for the *Destruction* means (11-16, owner 11-18)'),
    'destruction_scene_lint': (BLOCK, 'caller guard: destruction_use public readers only (11-17)'),
    'dungeon_ladder_lint': (BLOCK, 'the decision order table against the source'),
    'empty_rescue_lint': (BLOCK, 'n1-a life-546 town stop on an empty rescue (12-02); 0.2 s'),
    'equipment_rules_lint': (BLOCK, 'owner equipment rules in one table (E1, 11-22)'),
    'equipment_writer_lint': (BLOCK, 'gear wear/reset churn (E0, 11-22)'),
    'finale_hunt_gate_lint': (BLOCK, 'owner 11-26 no guardian hunting while the finale is prepared'),
    'finale_style_lint': (BLOCK, 'finale modules ask finale_style, not the class (12-05)'),
    'fundraising_route_lint': (BLOCK, 'owner 11-25 recall depth 50F+ dives, no 1F mining'),
    'home_relief_read_lint': (BLOCK, 'caller guard: relief_of only (review 11-23 (a)-9)'),
    'identification_take_lint': (BLOCK, 'n1-a life-546 seven take-and-put-back cycles (12-03)'),
    'item_identity_lint': (BLOCK, 'caller guard: item identity in one module (review S1)'),
    'line_of_fire_lint': (BLOCK, 'caller guard: named line-of-fire readings (review 11-17 N4)'),
    'magic_command_lint': (BLOCK, 'n1-e life-004 posted 81 absorbed magic commands (12-08)'),
    'melee_site_lint': (BLOCK, 'the Anti-melee cave death (10-23)'),
    'observed_loss_lint': (BLOCK, 'n1-b life-426 death on a misread observed loss (12-02)'),
    'pack_slot_lint': (BLOCK, 'rule 3 ratchet on the recurring town stops (11-30)'),
    'quest_plan_record_lint': (BLOCK, 'owner 11-23 a restart keeps the quest plan state'),
    'return_start_lint': (BLOCK, 'caller guard: the return latch through return_start (11-17 N6)'),
    'sale_key_lint': (BLOCK, 'a sale selected by a mutable inventory letter sells the wrong item'),
    'search_ban_lint': (BLOCK, 'owner 11-23 no search on Angband 99F/100F'),
    'stationary_reason_lint': (BLOCK, 'loop-guard stops on unregistered waits (review 11-23 K3)'),
    'step_gate_lint': (BLOCK, 'caller guard: steps pass the step gate and the 50F+ trap detection'),
    'store_attempt_ledger_lint': (BLOCK, 'rule 3 ratchet on the recurring town stops (11-30)'),
    'test_fakery_lint': (BLOCK, 'tests that manufacture the result they claim to prove'),
    'tier_reading_lint': (BLOCK, 'caller guard: named threat-tier readings (11-18 S6)'),
    'transaction_room_lint': (BLOCK, 'town-work audit cause 1 (12-02)'),
    'wait_registry_lint': (BLOCK, 'owner 12-10 one wait table for the haste upkeep'),
    'weight_halt_lint': (BLOCK, 'six weight-caused town stops in three days (11-30)'),
    # -- report: registration bookkeeping; a finding has only ever meant "add a row"
    'item_sink_lint': (REPORT, '103 s; refused 2 landings, both closed by Register commits; 89 commits to its adapters'),
    'town_structure_lint': (REPORT, '60 s; the same 2 refusals; town_work_review.json touched by 816 commits'),
    'reason_registry_lint': (REPORT, 'reasons.py touched by 99 commits; no [Fix] names the lint'),
    'state_registry_lint': (REPORT, 'state_registry.py touched by 139 commits; no [Fix] names the lint'),
    'town_visit_plan_lint': (REPORT, 'family -> stage rows (town rebuild 3-x); no [Fix] names the lint'),
    'departure_rescue_lint': (REPORT, 'leaf -> rescue rows; 11 commits to departure_rescues.py'),
    'deep_metrics_rule_lint': (REPORT, 'owner 12-15 80F+ changes name their deep_metrics rows; never blocks'),
    # -- drop: not run by the landing
    'lint_health_lint': (DROP, 'a lint of the lints: runs every lint again and reads the frozen KNOWN_FAILURES'),
    'ownership_claim_lint': (DROP, 'reports a count toward a target and never fails (its docstring)'),
}


def tree_env(tree: Path) -> dict[str, str]:
    env = os.environ.copy()
    env['PYTHONPATH'] = os.pathsep.join(str(tree / part) for part in ('src', 'tests', 'scripts'))
    env.setdefault('PYTHONIOENCODING', 'utf-8')
    return env


# ---------------------------------------------------------------- lints
def discover_lints(tree: Path) -> list[Path]:
    """Every ``scripts/*_lint.py`` of the tree (discovered; the tier comes from ``LINT_TIERS``)."""
    return sorted((tree / 'scripts').glob('*_lint.py'))


def tier_of(name: str) -> str:
    return LINT_TIERS.get(name, (BLOCK, ''))[0]


@dataclass
class LintResult:
    name: str
    returncode: int
    summary: str
    seconds: float
    tier: str = BLOCK


def run_lint_process(script: Path, tree: Path, env: dict[str, str]) -> tuple[int, str]:
    """One lint as a script in ``tree``: (exit code, stdout + stderr); -1 on the timeout."""
    try:
        run = subprocess.run([sys.executable, str(script)], cwd=tree, env=env, capture_output=True,
                             text=True, encoding='utf-8', errors='replace', timeout=LINT_TIMEOUT)
        return run.returncode, run.stdout + run.stderr
    except subprocess.TimeoutExpired:
        return -1, f'timeout after {LINT_TIMEOUT}s'


def run_lints(tree: Path, emit=print) -> list[LintResult]:
    out: list[LintResult] = []
    env = tree_env(tree)
    for script in discover_lints(tree):
        tier = tier_of(script.stem)
        if tier == DROP:
            emit(f'LINT skip {script.stem} (dropped from the landing: {LINT_TIERS[script.stem][1]})')
            continue
        if script.stem not in LINT_TIERS:
            emit(f'LINT unclassified {script.stem}: blocks until ops/check.py LINT_TIERS has its row')
        started = time.perf_counter()
        code, text = run_lint_process(script, tree, env)
        lines = [line for line in text.splitlines() if line.strip()]
        summary = lines[-1].strip() if lines else '(no output)'
        result = LintResult(script.stem, code, summary, round(time.perf_counter() - started, 1), tier)
        out.append(result)
        if code == 0:
            emit(f'LINT ok   {script.stem} rc=0: {summary}')
        elif tier == REPORT:
            emit(f'LINT REPORT: {script.stem} rc={code}: {summary}')
        else:
            emit(f'LINT FAIL {script.stem} rc={code}: {summary}')
        if code:
            for line in lines[-8:-1]:
                emit(f'    {line}')
    bad = sum(1 for result in out if result.returncode and result.tier != REPORT)
    reported = sum(1 for result in out if result.returncode and result.tier == REPORT)
    emit(f'LINTS-END bad={bad} reported={reported}')
    return out


# ---------------------------------------------------------------- tests
def load_runner(tree: Path):
    """The tree's own ``scripts/known_failures_check.py`` (its ``run_modules``) as a module."""
    path = tree / 'scripts' / 'known_failures_check.py'
    spec = importlib.util.spec_from_file_location(f'known_failures_check_{abs(hash(str(tree)))}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def module_of(test_id: str) -> str:
    return '.'.join(test_id.split(' ', 1)[0].split('.')[:2])


@dataclass
class TestResult:
    modules: list[str]
    tests: int
    failing: dict[str, str]                # id -> FAIL / ERROR
    own_failing: list[str]
    sibling_failing: list[str]
    seconds: float


def run_tests(tree: Path, own: list[str], sibling: list[str], workers: int = 2, batch: int = 6,
              log_dir: Path | None = None, emit=print) -> TestResult:
    modules = [*own, *sibling]
    started = time.perf_counter()
    if not modules:
        emit('TESTS-END modules=0 tests=0 failing=0 own=0 sibling=0 seconds=0')
        return TestResult([], 0, {}, [], [], 0.0)
    runner = load_runner(tree)
    progress = (lambda line: emit(f'  {line}'))
    failing, total = runner.run_modules(modules, workers, batch, None, log_dir, progress)
    seconds = round(time.perf_counter() - started, 1)
    own_set = set(own)
    own_failing = sorted(test_id for test_id in failing if module_of(test_id) in own_set)
    sibling_failing = sorted(test_id for test_id in failing if module_of(test_id) not in own_set)
    for test_id in own_failing:
        emit(f'FAIL: {test_id} [{failing[test_id]}] (own)')
    for test_id in sibling_failing:
        emit(f'SIBLING-RED: {test_id} [{failing[test_id]}]')
    emit(f'TESTS-END modules={len(modules)} tests={total} failing={len(failing)} '
         f'own={len(own_failing)} sibling={len(sibling_failing)} seconds={seconds:.0f}')
    return TestResult(modules, total, dict(sorted(failing.items())), own_failing, sibling_failing, seconds)


# ---------------------------------------------------------------- the whole check
@dataclass
class CheckResult:
    tree: str
    head: str
    lints: list[LintResult] = field(default_factory=list)
    selection: dict = field(default_factory=dict)
    tests: TestResult | None = None

    @property
    def lint_bad(self) -> int:
        return sum(1 for lint in self.lints if lint.returncode and lint.tier != REPORT)

    @property
    def lint_reported(self) -> int:
        return sum(1 for lint in self.lints if lint.returncode and lint.tier == REPORT)

    @property
    def ok(self) -> bool:
        return self.lint_bad == 0 and self.tests is not None and not self.tests.own_failing

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {'ok': self.ok, 'lint_bad': self.lint_bad, 'lint_reported': self.lint_reported, **asdict(self)}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
