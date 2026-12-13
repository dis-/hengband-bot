#!/usr/bin/env python3
"""Land a bot-client branch on main: select tests, check, rebase, merge, push, deploy.

Replaces the per-session ``land_*.sh`` / ``*_job.sh`` copies (2026-12-10).  MAINTAINABILITY.md
section 9 has the rule; ``ops/select_tests.py`` the test selection; ``ops/check.py`` the check.

    python ops/land.py select-tests <branch> [--base main] [--ceiling N] [--all-selected]
    python ops/land.py check <branch> [--tree PATH] [--workers 2] [--batch 6] [--out FILE]
    python ops/land.py land <branch> --dry-run      # rebase (in a throwaway worktree) + check only
    python ops/land.py land <branch>                # + merge, push, deploy (the real landing)

``land`` without ``--dry-run``:
 1. rebases the branch onto ``main`` in its own worktree (``.worktrees/<branch>``); DECISIONS.md
    rows that both sides appended merge by ``.gitattributes`` ``merge=union`` (no sed);
 2. regenerates the town work manifest and commits it when it changed (as the old scripts did);
 3. runs ``check`` on that tree and stops on a blocking lint or a failing test of the branch's own
    modules (owner 2026-12-13: own tests and recent tests naming a changed function; no
    KNOWN_FAILURES list; a red sibling is printed as ``SIBLING-RED:`` and does not stop it);
 4. calls ``<guard-tools>/merge_with_hold.sh`` (PDCA_SKIP_TESTS merge, checks.json entry), which
    prints ``LANDED <branch>`` or ``HELD``;
 5. optionally tags ``bot-<sha9>`` (``--tag``; the old flow never created tags);
 6. ``git push origin main`` -> ``PUSHED``;
 7. ``<guard-tools>/deploy_viewing.sh`` (restarts every non-paused bot; its last line is ``bot-<sha9>``).
Every run ends with ``LAND-RC=<n>``.  The deploy and merge scripts stay outside git because they hold
the server's ssh key path and the PDCA ledger paths under C:\\hengband-backups.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from ops import check as checking  # noqa: E402
from ops import select_tests as selecting  # noqa: E402

RC_OK = 0
RC_CHECK_FAILED = 1
RC_USAGE = 2
RC_REBASE = 3
RC_HELD = 4
RC_PUSH = 5
RC_DEPLOY = 6
RC_MAIN_MOVED = 7
DEFAULT_GUARD_TOOLS = Path(os.environ.get('HENGBOT_GUARD_TOOLS', r'C:\hengband-backups\guard-tools'))


def emit(line: str) -> None:
    print(line, flush=True)


def git(*args: str, cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    run = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace')
    if check and run.returncode:
        raise RuntimeError(f'git {" ".join(args)} (in {cwd}): {(run.stderr or run.stdout).strip()}')
    return run


def repo_root(start: Path) -> Path:
    """The main checkout (the parent of the common .git directory), wherever ``start`` is."""
    common = Path(git('rev-parse', '--path-format=absolute', '--git-common-dir', cwd=start).stdout.strip())
    return common.parent


def rev(name: str, cwd: Path) -> str:
    return git('rev-parse', '--verify', f'{name}^{{commit}}', cwd=cwd).stdout.strip()


def branch_worktree(repo: Path, branch: str) -> Path | None:
    """The worktree that has ``branch`` checked out, if any."""
    current: Path | None = None
    for line in git('worktree', 'list', '--porcelain', cwd=repo).stdout.splitlines():
        if line.startswith('worktree '):
            current = Path(line[len('worktree '):])
        elif line == f'branch refs/heads/{branch}' and current is not None:
            return current
    return None


def is_clean(tree: Path) -> bool:
    return not [line for line in git('status', '--porcelain', cwd=tree).stdout.splitlines()
                if not line.startswith('??')]


# ---------------------------------------------------------------- rebase
def rebase_onto(tree: Path, onto: str) -> bool:
    """Rebase the checkout in ``tree`` onto ``onto``.  A conflict aborts the rebase and returns False.

    DECISIONS.md is merged by ``merge=union`` (.gitattributes), so two branches that each append a row
    no longer conflict there; any conflict that remains is a real one and needs a hand.
    """
    run = git('rebase', onto, cwd=tree, check=False)
    if run.returncode:
        conflicted = git('diff', '--name-only', '--diff-filter=U', cwd=tree, check=False).stdout.split()
        emit(f'REBASE-STUCK conflicts={conflicted}')
        git('rebase', '--abort', cwd=tree, check=False)
        return False
    return True


def regenerate_manifest(tree: Path) -> None:
    """``town_work_manifest.py --write`` and a commit when the manifest changed (as the old scripts did)."""
    script = tree / 'scripts' / 'town_work_manifest.py'
    if not script.exists():
        return
    subprocess.run([sys.executable, str(script), '--write'], cwd=tree, env=checking.tree_env(tree),
                   capture_output=True, text=True, encoding='utf-8', errors='replace')
    if not is_clean(tree):
        git('commit', '-qam', 'Regenerate the town work manifest after the rebase\n\n'
            'town_work_manifest.py --write after rebasing onto main (ops/land.py).', cwd=tree)
        emit('MANIFEST-REGENERATED')


# ---------------------------------------------------------------- stages
def do_select(repo: Path, head: str, base: str, ceiling: int) -> selecting.Selection:
    selection = selecting.select_for(head, base, ceiling, repo)
    emit(f'SELECT own={len(selection.own)} sibling={len(selection.kept_siblings)} '
         f'sibling-candidates={len(selection.sibling)} changed-defs={len(selection.changed_defs)} '
         f'selected={len(selection.selected)} left-out={len(selection.left_out)} ceiling={ceiling} '
         f'recent-days={selecting.RECENT_DAYS} reference={selection.reference}')
    if selection.plain_words:
        emit(f'PLAIN-WORDS not searched (one word in more than {selecting.PLAIN_WORD_HITS} recent modules): '
             f'{", ".join(selection.plain_words)}')
    if selection.left_out:
        emit(f'LEFT-OUT {len(selection.left_out)} sibling module(s) above the ceiling (not run):')
        for name in selection.left_out:
            emit(f'  left-out {name}')
    return selection


def do_check(tree: Path, base: str, args) -> checking.CheckResult:
    head = rev('HEAD', tree)
    result = checking.CheckResult(str(tree), head)
    result.lints = checking.run_lints(tree, emit)
    if result.lint_bad:
        emit('CHECK-FAILED lints')
        return result
    selection = do_select(tree, head, base, args.ceiling)
    result.selection = selection.as_dict()
    log_dir = Path(args.out).with_suffix('.logs') if args.out else None
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
    result.tests = checking.run_tests(tree, selection.own, selection.kept_siblings, args.workers, args.batch,
                                      log_dir, emit)
    emit('CHECK-OK' if result.ok else 'CHECK-FAILED tests')
    return result


def default_out(branch: str) -> Path:
    stamp = time.strftime('%Y%m%d-%H%M%S')
    return Path(tempfile.gettempdir()) / 'hengbot-land' / f'{branch.replace("/", "_")}-{stamp}.json'


def finish(code: int) -> int:
    emit(f'LAND-RC={code}')
    return code


def cmd_select(args) -> int:
    repo = repo_root(Path(args.repo))
    selection = do_select(repo, rev(args.branch, repo), args.base, args.ceiling)
    for name in selection.own:
        emit(f'  run {name} (own)')
    for name in selection.kept_siblings:
        emit(f'  run {name} (sibling: {", ".join(selection.hits.get(name, []))})')
    if args.json:
        Path(args.json).write_text(json.dumps(selection.as_dict(), indent=1) + '\n', encoding='utf-8')
    return RC_OK


def cmd_check(args) -> int:
    repo = repo_root(Path(args.repo))
    tree = Path(args.tree) if args.tree else branch_worktree(repo, args.branch)
    if tree is None:
        emit(f'NO-TREE: {args.branch} is not checked out in a worktree; pass --tree')
        return finish(RC_USAGE)
    if rev('HEAD', tree) != rev(args.branch, repo) or not is_clean(tree):
        emit(f'TREE-MISMATCH: {tree} is not a clean checkout of {args.branch}')
        return finish(RC_USAGE)
    args.out = args.out or str(default_out(args.branch))
    result = do_check(tree, args.base, args)
    result.write(Path(args.out))
    emit(f'RESULT {args.out}')
    return finish(RC_OK if result.ok else RC_CHECK_FAILED)


def sh() -> str:
    for name in ('sh', 'bash'):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError('no sh/bash on PATH')


def cmd_land(args) -> int:
    repo = repo_root(Path(args.repo))
    branch = args.branch
    tree = branch_worktree(repo, branch)
    if tree is None or not is_clean(tree):
        emit(f'NO-TREE: {branch} needs a clean worktree of its own')
        return finish(RC_USAGE)
    main_before = rev(args.base, repo)
    emit(f'MAIN {main_before[:10]}  BRANCH {rev(branch, repo)[:10]}  {"DRY-RUN" if args.dry_run else "LAND"}')
    args.out = args.out or str(default_out(branch))
    throwaway: Path | None = None
    try:
        if args.dry_run:
            # The branch ref is never moved in a dry run: rebase a detached copy of its tip.
            throwaway = Path(tempfile.mkdtemp(prefix='land-dry-', dir=repo / '.worktrees'))
            git('worktree', 'add', '--detach', str(throwaway), rev(branch, repo), cwd=repo)
            work = throwaway
        else:
            work = tree
        if not rebase_onto(work, main_before):
            return finish(RC_REBASE)
        regenerate_manifest(work)
        emit(f'REBASED {rev("HEAD", work)[:10]} markers={_markers(work)}')
        result = do_check(work, args.base, args)
        result.write(Path(args.out))
        emit(f'RESULT {args.out}')
        if not result.ok:
            return finish(RC_CHECK_FAILED)
        if args.dry_run:
            emit('DRY-RUN-END (not merged, not tagged, not pushed, not deployed)')
            return finish(RC_OK)
        return finish(publish(repo, branch, main_before, result, args))
    finally:
        if throwaway is not None:
            git('worktree', 'remove', '--force', str(throwaway), cwd=repo, check=False)


def _markers(tree: Path) -> int:
    path = tree / 'DECISIONS.md'
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding='utf-8', errors='replace').splitlines()
               if line.startswith(('<<<<<<< ', '>>>>>>> ')) or line == '=======')


def publish(repo: Path, branch: str, main_before: str, result, args) -> int:
    """merge_with_hold.sh -> optional tag -> push -> deploy (never reached in a dry run)."""
    if rev(args.base, repo) != main_before:
        emit('MAIN-MOVED')
        return RC_MAIN_MOVED
    tools = Path(args.guard_tools)
    tests = (result.selection or {}).get('own', [])
    entry = json.dumps({'id': branch, 'owner': args.owner, 'tests': tests}, ensure_ascii=False)
    merged = subprocess.run([sh(), str(tools / 'merge_with_hold.sh'), branch, branch, entry], cwd=repo,
                            capture_output=True, text=True, encoding='utf-8', errors='replace',
                            stdin=subprocess.DEVNULL)
    output = (merged.stdout + merged.stderr).strip().splitlines()
    for line in output[-5:]:
        emit(line)
    if not any(line.startswith('LANDED') for line in output):
        return RC_HELD
    sha = rev('main', repo)[:9]
    if args.tag:
        git('tag', f'bot-{sha}', sha, cwd=repo)
        emit(f'TAGGED bot-{sha}')
    push = git('push', '-q', 'origin', 'main', *([f'bot-{sha}'] if args.tag else []), cwd=repo, check=False)
    if push.returncode:
        emit(f'PUSH-FAILED {push.stderr.strip()[-300:]}')
        return RC_PUSH
    emit('PUSHED')
    if args.no_deploy:
        emit('DEPLOY-SKIPPED (--no-deploy)')
        return RC_OK
    deploy = subprocess.run([sh(), str(tools / 'deploy_viewing.sh')], cwd=repo, capture_output=True,
                            text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    for line in (deploy.stdout + deploy.stderr).strip().splitlines()[-3:]:
        emit(line)
    return RC_OK if deploy.returncode == 0 else RC_DEPLOY


# ---------------------------------------------------------------- command line
def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = top.add_subparsers(dest='command', required=True)

    def common(p, tests: bool) -> None:
        p.add_argument('branch')
        p.add_argument('--repo', default='.', help='any checkout of the repository (default: cwd)')
        p.add_argument('--base', default='main', help='the branch landed on (default main)')
        p.add_argument('--ceiling', type=int, default=selecting.DEFAULT_CEILING,
                       help=f'most sibling test modules to run; own tests are never cut '
                            f'(default {selecting.DEFAULT_CEILING})')
        if tests:
            p.add_argument('--workers', type=int, default=2,
                           help='test lanes (known_failures_check caps at 2; 2 measured safe 2026-12-10)')
            p.add_argument('--batch', type=int, default=6, help='modules per test process')
            p.add_argument('--out', help='machine-readable result (default: %%TEMP%%/hengbot-land/...)')

    p = sub.add_parser('select-tests', help='print the test modules a landing of <branch> runs')
    common(p, tests=False)
    p.add_argument('--json', help='write the selection here')
    p.set_defaults(func=cmd_select)
    p = sub.add_parser('check', help='lints + selected tests on a checkout of <branch>')
    common(p, tests=True)
    p.add_argument('--tree', help='the checkout to check (default: the worktree of <branch>)')
    p.set_defaults(func=cmd_check)
    p = sub.add_parser('land', help='rebase, check, merge, push, deploy')
    common(p, tests=True)
    p.add_argument('--dry-run', action='store_true', help='rebase a throwaway copy and check; nothing else')
    p.add_argument('--guard-tools', default=str(DEFAULT_GUARD_TOOLS),
                   help='directory of merge_with_hold.sh / deploy_viewing.sh (env HENGBOT_GUARD_TOOLS)')
    p.add_argument('--owner', default='opus', help='owner field of the checks.json entry')
    p.add_argument('--tag', action='store_true', help='also create and push a bot-<sha9> tag')
    p.add_argument('--no-deploy', action='store_true', help='stop after the push')
    p.set_defaults(func=cmd_land)
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except RuntimeError as error:
        emit(f'ERROR {error}')
        return finish(RC_USAGE)


if __name__ == '__main__':
    raise SystemExit(main())
