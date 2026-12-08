---
name: continuous-api-integration
description: "Use when a project maintains a prototype or source branch that must be continuously integrated into a target branch, or when the project defines `workflows/<name>/roles.json` and expects recurring multi-agent orchestration. Also use when asked to automate branch sync, mock-to-real API integration, E2E/regression gating, live PR updates, or squash-merge gating across branches, including when running under Orca, Herdr, or another agent workbench."
summary: "Continuously integrate a source branch into a target branch with patrolled rebase, API/E2E gating, live PR updates, and squash merge, dispatching through Orca, Herdr, or a configured workbench."
---

# API Integration Orchestrator

Run a recurring, multi-role integration loop for a project that develops on a source branch and integrates into a target branch. `roles.json` is the source of truth; conversation history is not.

## Roles

- **Orchestrator** — you, the current agent. Owns workbench resolution, configuration checks, gating, dispatch, and reporting. Do not do role work inline when a configured role can do it.
- **Inspector** — persistent session that watches the source/target branches and open PRs on a schedule.
- **Developer** — linear rebase and conflict resolution, mock-to-real API integration, and fixes for failures.
- **Tester/PR** — E2E, smoke, static checks, guardrails, full regression, PR updates, and merge execution.

The resolved workbench adapter decides how roles are started, prompted, waited on, and read. Apply each role's configured `host`, `harness`, `model`, `effort`, and `skills`.

## 1. Resolve the workbench

Run:

```bash
python3 scripts/detect_workbench.py <project-root> --workflow <name>
```

Resolution order:

1. `HERDR_ENV=1` → `herdr`;
2. `TERM_PROGRAM=Orca` or any `ORCA_*` environment variable → `orca`;
3. `workbench` in `roles.json` → that value;
4. otherwise → `orca`.

Auto-detection wins over configuration; configuration is the fallback when the environment is undetectable. If the result has no adapter in `references/workbenches.md`, stop and ask the user how to dispatch roles. Never silently use Orca for an explicitly configured workbench.

**Complete when:** the workbench and its dispatch adapter are named before any role starts.

## 2. Load and validate configuration

Config path: `<project>/workflows/<name>/roles.json` (`<name>` defaults to `continuous-api-integration`). Run:

```bash
python3 scripts/check_roles.py <project-root> --workflow <name>
```

If the file is missing or incomplete, **stop before any git or PR operation**. List every missing field, then ask the user to set:

- `branches.source` and `branches.target`;
- for each role: `host` (default `local`), `harness`, `model`, `effort`, and optional `skills`.

Write only the values the user confirms back to `roles.json`, re-run the check, then continue. Never invent host/harness/model values or reuse another project's configuration. See `references/configuration.md` for the schema and setup dialogue.

Also read `git config remote.origin.url` and follow the project's `AGENTS.md`/`CLAUDE.md` git identity rules before commits or `gh` calls.

**Complete when:** the check exits 0.

## 3. Patrol (inspector)

Keep the inspector in a persistent session (`keepOpen: true`) using the resolved adapter. On every hourly tick:

1. Run `/compact` first.
2. `git fetch origin`.
3. Read `origin/<source>` and `origin/<target>` commit hashes and compare them with `state.baselineFile` (default `workflows/<name>/.state/baseline.json`, not committed).
4. List open PRs with base `<target>`:

   ```bash
   gh pr list --base <target> --state open \
     --json number,title,mergeable,url,headRefName
   ```

Trigger the pipeline when either branch hash changed **or** any PR reports `CONFLICTING`. On trigger, write the new baseline first, then notify the orchestrator with the changed refs and conflicting PRs. If nothing changed and no conflict, stay silent.

First run (no baseline): write the current hashes; trigger only if a conflicting PR exists.

## 4. Integration pipeline

Before dispatching, ask the user to run `/compact`. Run roles in order and stop at the first gate failure.

1. **Linear rebase** (developer). Bring `<target>` up to date by rebasing its commits onto `origin/<source>`:

   ```bash
   git fetch origin
   git checkout <target>
   git rebase origin/<source>
   ```

   Resolve every conflict; keep history linear with no merge commits. If the target branch is protected, report the block; do not bypass it.

2. **API integration and E2E** (developer, then tester). Replace remaining mock APIs with real backend integration; add and run E2E tests.

3. **Smoke, CI, static checks, guardrails** (tester). Run the project's checks. Send any failure back to the developer and retest until green.

4. **Live PR update** (`/pr`, tester; developer fixes). Commit and push continuously with `--force-with-lease` — never plain `--force`, and never leave commits only local. Use the `/pr` skill when available. Resolve guardrail blocks or conflicts until GitHub reports `MERGEABLE`.

5. **Full regression and merge** (tester). Run the full regression suite. Merge only when all gates pass:

   - smoke/CI/static/guardrail checks green;
   - PR `MERGEABLE`;
   - full regression green.

   Then squash merge:

   ```bash
   gh pr merge --squash
   ```

   Report the merged PR, check results, and any residual risk. Never merge on a partial or stale signal.

## Quick reference

| Gate | Evidence |
| --- | --- |
| Workbench | detection or configured adapter named |
| Config | `check_roles.py` exits 0 |
| Patrol | baseline updated, orchestrator notified |
| Rebase | linear history, conflicts resolved |
| API/E2E | real integration, E2E passing |
| Checks | smoke/CI/static/guardrail green |
| PR | `MERGEABLE`, commits pushed |
| Merge | full regression green |

## Red flags — stop

- Dispatching before resolving the workbench.
- Using Orca dispatch rules while `HERDR_ENV=1`.
- Treating Herdr as controllable outside a Herdr-managed pane.
- Silently falling back to Orca when `workbench` names another adapter.
- Starting work because `roles.json` "probably exists".
- Filling in harness/model values yourself.
- Patrol ticks without `/compact`.
- Treating a silent patrol tick as a failure.
- Merge commits or plain `--force`.
- Merging before full regression.
- Hardcoding another project's repo, branches, or models.
