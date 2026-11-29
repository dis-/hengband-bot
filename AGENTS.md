# AGENTS.md — Hengband bot (hengbot)

External Python bot that plays Hengband through the game's `--bot-json-output`
JSONL mode (see `README.md`). Developed alongside the C++ emitter on branch
`codex/bot-json-output` (PR #5488) of `dis-/hengband`.

Tests: `PYTHONPATH=src <python> -m unittest discover -s tests`
(use the codex runtime python, not the WindowsApps `python` stub).

## Authoritative depth requirements

Claude Code and other agents must use this table when implementing equipment
selection or descent gates. It supersedes earlier discussion and provisional
speed requirements.

| Dungeon depth | Adds to the shallower bands | Recommended / optimization |
| --- | --- | --- |
| 1-19F | No additional resistance requirement | Maximize offense and defense. |
| 20F | Free action and fire resistance | Poison resistance is recommended. |
| 21-25F | Confusion resistance | Poison resistance is recommended. |
| 26-30F | Poison, cold, electricity and acid resistance | Maximize offense and defense after satisfying it. |
| 31-39F | Chaos resistance | Add no further mandatory resistance. |
| 40-49F | Nether resistance | Nether resistance is required from 40F onward. |
| 50-69F | Telepathy and a usable `*Destruction*` method | No speed requirement. |
| 70-90F | Shard resistance outside the ring slots from 80F (`resist_shard`, `RING_EXCLUDED_ABILITIES`: owner 2026-11-28 「今のまま。貴重な指輪枠を使うべきではない。」; `SHARD_RESIST_DEPTH` 80, 70F until 2026-11-29: the rocket's min(hp/4, 800) first comes native at 70F, owner 2026-11-28 「特に理由がなければ80Fのゲートに破片耐性をつけるとよいだろう。理由があれば変えて良い」), and speed `+10`, permanent or sustained for the dive (`haste_sustain`: 20 Speed doses -- the Magic-Eater's reliable absorbed Speed charges plus carried Potions of Speed -- at departure, 2 on the floor, the haste kept up while an awake hostile is in view or sensed) | Exploration of 80-90F (80F is the Ring of Speed's generation level; owner 2026-11-28 「80Fから90Fまでは危険度に大きな変化はない。80Fで足りなければもう少し深く潜っても良い。」) is allowed. Short of it the character works the deepest admitted floor (`angband_cap` speed ceiling). A hunt floor (80-90F, +25 unmet) is explored and left like any other floor of its depth; its level feeling ends nothing (the 2026-11-28 feeling skip was withdrawn 2026-11-29). |
| 91F+ | Speed `+25`, and as many resistances as reasonably possible | Do not descend from 90F until this strict gate is satisfied. |

The requirement at a depth is the union of its band and every shallower band
(owner 2026-11-04 「要求は深くなるごとにAND条件で厳しくする想定」): a deeper band
never asks for less. `DEPTH_ABILITY_REQUIREMENTS` in `policy_constants.py` is the
one table; the policy's depth gates and the equipment optimizer both read it.

Supporting rules:

- Telepathy and the `*Destruction*` requirement begin at 50F, not 80F.
- Short of 50F an owned `*Destruction*` staff is still carried once the worn
  loadout's device skill makes it reliable, and the gear that does so is valued
  like full telepathy in the loadout comparison, never forced (owner
  2026-11-15 「深さに関係なく持っていく」; `equipment_utility`,
  `destruction_use.staff_carry_uses`).
- A character held at Angband 50F+ whose dives keep 4 items or fewer with two or
  more emergencies (escapes or emergency `*Destruction*`) five times in a row has
  the Angband cap lowered 10 floors below its saved recall depth (no shallower
  than 50F and the deepest reached minus 20F) until the recall depth is reset
  there; it then lands there and descends by the stairs (`overextend_ceiling`,
  supervisor 2026-11-29, n1-b life-423's one-floor 90F dives).
- A spell may satisfy an ability requirement only when its success rate is at
  least 90 percent.
- Weight is not an equipment comparison criterion.
- Weapon offense means expected damage per player turn against AC 100 using the
  current character's stats and number of blows. A higher single-hit value that
  lowers total damage because it reduces blows is a downgrade.
- Among loadouts satisfying the depth requirements, maximize offense and
  defense. Do not trade away a required resistance or ability for raw AC or
  damage.

---

## Getting a Claude Code review (Codex → Claude Code)

Claude Code can review changes headlessly — the mirror image of
`codex exec review --uncommitted`. Codex triggers it by running the `claude`
CLI as a shell command:

```
claude -p "/code-review" --output-format json
```

- `/code-review` reviews the current git diff of the working directory.
  For a GitHub PR: `claude -p "/review <pr-url>"`.
  Free-form: `claude -p "Review the uncommitted diff for correctness bugs; report file:line."`
- Run it inside the repo to review, or add `--add-dir <repo>`.

### What is required (4 things)

1. **The `claude` CLI must be runnable.** On this machine it is
   `C:\Users\user\node-portable\node-v24.17.0-win-x64\claude` (on PATH; needs
   Node). Codex's sandbox must allow executing it.

2. **Headless mode:** always pass `-p` / `--print` (one shot, prints to stdout,
   no TTY). Add `--output-format json` for a parseable result.

3. **Authentication — the real gotcha.** This machine's Claude Code is signed in
   via a session token at `C:\Users\user\.claude\.credentials.json`; there is NO
   `ANTHROPIC_API_KEY`. Codex runs as a *different* Windows user
   (`CodexSandboxOffline`) and cannot read that file, so `claude` would run
   unauthenticated. Bridge it with EITHER:
   - `ANTHROPIC_API_KEY=<key>` in Codex's environment (simplest, cross-user), OR
   - `CLAUDE_CONFIG_DIR=C:\Users\user\.claude` plus read access to that file.

4. **Non-interactive permissions.** Headless Claude still gates its tools and
   will stall on an approval prompt. Use ONE of:
   - `--permission-mode plan` — read-only, ideal for a review (no edits), OR
   - `--allowedTools "Read Grep Glob Bash"` — pre-approve the read/search tools, OR
   - `--dangerously-skip-permissions` — bypass all checks (fine inside Codex's
     own sandbox).

### Copy-paste

```bash
# bash, with an API key (recommended — works across users)
ANTHROPIC_API_KEY=sk-... claude -p "/code-review" \
  --add-dir C:\hengband\bot-client --permission-mode plan --output-format json
```

```powershell
# PowerShell equivalent
$env:ANTHROPIC_API_KEY = "sk-..."
claude -p "/code-review" --add-dir C:\hengband\bot-client --permission-mode plan --output-format json
```

```bash
# inside Codex's sandbox, bypassing prompts (no API key needed if config is shared)
claude -p "Review the uncommitted git diff for correctness bugs; list file:line findings." `
  --dangerously-skip-permissions
```

`claude -p` prints the review to stdout; Codex captures and acts on it. To wire
it into a workflow, put the `claude -p ...` call in Codex's pre-commit step or
`notify` hook.

### Notes
- For the C++ emitter, run the same command in
  `C:\hengband\.worktrees\bot-json-output` (or `--add-dir` it).
- To make this available in every Codex session (both repos), copy this section
  to a global `C:\Users\user\.codex\AGENTS.md`.
- Symmetry: the reverse (Claude → Codex) is
  `codex exec --ignore-user-config -m gpt-5.5 -s read-only review --uncommitted`
  (the `--ignore-user-config` sidesteps the config.toml `service_tier` mismatch).

## Maintainability rules (read before changing code)

`MAINTAINABILITY.md` holds the rules every change must follow (decide from board facts not race/class ids,
never stop on an unmeetable requirement, one place answers one question, named constants with evidence,
remove superseded rules, verify by running not by reading). Record changed in-game decisions in `DECISIONS.md`.
