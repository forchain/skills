---
name: api-integration-orchestrator
description: "Use when a project maintains a prototype or source branch that must be continuously integrated into a target branch, or when the project defines `workflows/<name>/roles.json` and expects recurring multi-agent orchestration. Also use when asked to automate branch sync, mock-to-real API integration, E2E/regression gating, live PR updates, or squash-merge gating across branches."
summary: "Continuously integrate a source branch into a target branch with patrolled rebase, API/E2E gating, live PR updates, and squash merge."
---

# API Integration Orchestrator

Run a recurring, multi-role integration loop for a project that develops on a source branch and integrates into a target branch. `roles.json` is the source of truth; conversation history is not.

## Roles

- **Orchestrator** — you, the current agent. Owns configuration checks, gating, dispatch, and reporting. Do not do role work inline when a configured role can do it.
- **Inspector** — persistent session that watches the source/target branches and open PRs on a schedule.
- **Developer** — linear rebase and conflict resolution, mock-to-real API integration, and fixes for failures.
- **Tester/PR** — E2E, smoke, static checks, guardrails, full regression, PR updates, and merge execution.

Dispatch with the project's orchestration mechanism. In Orca, use `/orchestration`; otherwise use the equivalent subagent or worker facility. Apply each role's configured `host`, `harness`, `model`, `effort`, and `skills`.

## 1. Load and validate configuration

Config path: `<project>/workflows/<name>/roles.json`. Run:

```bash
python3 scripts/check_roles.py <project-root> --workflow <name>
```

If the file is missing or incomplete, **stop before any git or PR operation**. List every missing field, then ask the user to set:

- `branches.source` and `branches.target`;
- for each role: `host` (default `local`), `harness`, `model`, `effort`, and optional `skills`.

Write only the values the user confirms back to `roles.json`, re-run the check, then continue. Never invent host/harness/model values or reuse another project's configuration. See `references/configuration.md` for the schema and setup dialogue.

Also read `git config remote.origin.url` and follow the project's `AGENTS.md`/`CLAUDE.md` git identity rules before commits or `gh` calls.

**Complete when:** the check exits 0.

## 2. Patrol (inspector)

Keep the inspector in a persistent session (`keepOpen: true`). On every hourly tick:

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

## 3. Integration pipeline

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
| Config | `check_roles.py` exits 0 |
| Patrol | baseline updated, orchestrator notified |
| Rebase | linear history, conflicts resolved |
| API/E2E | real integration, E2E passing |
| Checks | smoke/CI/static/guardrail green |
| PR | `MERGEABLE`, commits pushed |
| Merge | full regression green |

## Red flags — stop

- Starting work because `roles.json` "probably exists".
- Filling in harness/model values yourself.
- Patrol ticks without `/compact`.
- Treating a silent patrol tick as a failure.
- Merge commits or plain `--force`.
- Merging before full regression.
- Hardcoding another project's repo, branches, or models.
