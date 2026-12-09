---
name: continuous-api-integration
description: "Use when a project maintains a prototype or source branch that must be continuously integrated into a target branch, or when the project defines `workflows/<name>/roles.json` and expects recurring multi-agent orchestration. Also use when asked to automate branch sync, mock-to-real API integration, E2E/regression gating, live PR updates, squash-merge gating, or post-merge deployment across branches, including when running under Orca, Herdr, or another agent workbench."
summary: "Continuously integrate a source branch into a target branch with merge-based sync, API/E2E gating, an early PR kept updated with every fix, squash merge, and a post-merge DevOps deployment, dispatching through Orca, Herdr, or a configured workbench."
---

# API Integration Orchestrator

Run a recurring, multi-role integration loop for a project that develops on a source branch and integrates into a target branch. `roles.json` is the source of truth; conversation history is not.

## Roles

- **Orchestrator** — you, the current agent. Owns workbench resolution, configuration checks, gating, dispatch, and reporting. Do not do role work inline when a configured role can do it.
- **Inspector** — persistent session that watches the source/target branches and open PRs on an hourly schedule, and polls running `developer`, `tester_pr`, and `devops` roles every 10 minutes for stalls.
- **Developer** — merge-based branch sync and conflict resolution, mock-to-real API integration, and fixes for failures. It resolves conflicts directly and does not wait for confirmation. It runs only the narrow check that proves its own change and leaves QA-owned suites to `tester_pr`.
- **Tester/PR (`tester_pr`)** — E2E, smoke, static checks, guardrails, full regression, PR updates, and merge execution.
- **DevOps (`devops`)** — post-merge deployment of the merged `<target>`, with a success check on the deployed commit or health probe. It starts only after the squash merge is green.

The resolved workbench adapter decides how roles are started, prompted, waited on, and read. Apply each role's configured `host`, `harness`, `model`, `effort`, and `skills`.

## Stop and report

When configuration and environment disagree, a needed permission is missing, or a role fails to start, stop that role and report to the user before trying anything else: name the role, its configured value, the exact error or catalog result, and the alternatives the host actually offers. Write a replacement to `roles.json` only after the user chooses it. Never substitute a host, agent, model, or worktree and continue.

## Failure loop

A conflict, failing check, or merge block after a role is running is work for the pipeline, not a stop condition: dispatch `developer` with the exact failure, then `tester_pr` to retest, and repeat until green. A failed deployment goes back to `devops` with the exact error and is retried the same way. Report and stop only when the loop cannot progress — the same failure repeats with no new information, a permission is missing, or the user must choose.

## Dispatch directive

Every task sent to `developer`, `tester_pr`, `devops`, or `inspector` starts with this directive; it is part of the task, not advice:

> Report upward immediately. Blocked, failed, red-gated, missing a required tool, package, or permission, timed out, or 10 minutes without progress: stop and report to the orchestrator now — from a worker, `orca orchestration ask --question "<blocker>"`; from a terminal, `orca orchestration send --type escalation --priority high --to <orchestrator handle>`. Name your role, the exact command, the full error, what you tried, and what you need. Report at the moment it happens, and end every task with what changed, the exact commands run and their results, and what remains. A failing check or test is not a stop condition: diagnose it, apply the fix, push it to the PR branch, and continue in the same task. Never stop mid-way at the input prompt after diagnosing a failure; stop only for the blockers above.

`<orchestrator handle>` is the literal terminal handle of the coordinating terminal (for example `term_b8f0…`), substituted before dispatch. In terminal mode the word `orchestrator` and any email address have no mailbox; a role sending `--to orchestrator` loses its report. A role with no working upward channel is a dispatch defect; fix the channel before sending work.

## Context compression

Long sessions accumulate stale transcripts. Before each hourly patrol tick and before a role's first pipeline task, send this compression prompt as a normal instruction. Do not compress on the 10-minute supervision polls.

> Compress your context now. Keep only the approved plan, resolved role settings, baseline commit hashes, open PRs and their gate states, and unresolved failures. Drop transcripts, tool output, and resolved detail.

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

If the file is missing or incomplete, **stop before any git or PR operation** and ask once for every value the check reports. Name all five canonical role keys — `orchestrator`, `inspector`, `developer`, `tester_pr`, `devops`; treat a shorthand such as `tester` as a question to confirm as `tester_pr`, not a key to write:

- `branches.source` and `branches.target`;
- for each role: `harness`, `model`, and `effort`; `host` defaults to `local`; `skills` is optional;
- optional `pipeline.apiIntegration`: `required` (default) or `skip`.

Write only the values the user confirms back to `roles.json`, re-run the check, then continue. Never invent host/harness/model values or reuse another project's configuration. See `references/configuration.md` for the schema and a ready-to-send setup request.

Also read `git config remote.origin.url` and follow the project's `AGENTS.md`/`CLAUDE.md` git identity rules before commits or `gh` calls.

**Complete when:** the check exits 0.

## 3. Preflight hosts, agents, and models

Verify every role against the catalog of the host where it will run, before dispatch. Use the worktree selector dispatch will use; on this machine that is `--worktree path:<project-root>`, not `active` (which returns `selector_not_found` outside a workspace). For Orca:

```bash
orca agent installed --worktree <selector> --json
orca agent models --agent <harness> --worktree <selector> --json
```

The catalog is the authority:

- `harness` is an installed agent `id` (`result.agents[].id`);
- `model` is a listed provider ID (`result.models[].id`) — provider IDs are host-specific and longer than shorthand, such as `gpt-6.2-sol`, not `sol`;
- `effort` is one of that model's `efforts[].value`; if the model lists none, report `effort` as unverified.

A `model_catalog_unavailable` result means the harness exposes no catalog; report `model` and `effort` as unverified and confirm them with the user.

Herdr preflight is in `references/workbenches.md`. A role on another host needs that workspace's selector, or `--environment <id>` for a paired server. If the configured host has no resolvable workspace or catalog, report the role as unverified; never preflight the local catalog in its place.

On any mismatch, stop and report per **Stop and report** with the available IDs and efforts. Update `roles.json` with the user's choice, then re-run the check and this preflight.

The catalog proves a value exists, not that a launched process uses it. After launch, before sending the role's first task, read its terminal and confirm the status bar shows the configured model, effort, and full-access mode (for Codex, for example, the model, effort, and `YOLO mode`). A fallback or default model, or an approval/sandbox mode, means the launch did not take the configuration: relaunch with the harness's config override.

**Complete when:** every role's `harness`, `model`, and `effort` is verified on its execution host, or the user has confirmed a replacement; and every launched role shows those values in its status bar.

## 4. Review gate

Before starting the inspector or dispatching any role, send the user one review message and wait for explicit approval. Include:

- the workbench and adapter;
- `branches.source` → `branches.target`;
- each role's `host`, `harness`, `model`, and `effort`, with its preflight result;
- the pipeline plan: the steps that run, the `pipeline.apiIntegration` mode, and each external check with its fallback;
- the permissions the run needs — database access, API credentials, remote-host login, secret files — and which are missing; ask the user which apply when the project does not say;
- test database boundaries: truncation is allowed; dropping the database, altering schemas outside a temporary DDL database, and touching shared or production data are forbidden. Verify the database role has `CREATEDB` (and `SUPERUSER` when the project's DDL tests need it) before dispatch, and record the result;
- the full-access, non-interactive launch mode for terminal roles, including yolo/no-approval mode when the user requests it or the harness supports it (for example Codex `--dangerously-bypass-approvals-and-sandbox`), and that writing roles run in isolated worktrees;
- each writing role's worktree path, and the local environment its tests need — tool paths, packages to install, test database or test mode. A fresh worktree has no ignored dependency directory (`node_modules`, `.venv`) and no uncommitted env file, so each writing role installs or links dependencies per project docs before running checks. Name the user-approved test environment variables (for example `TEST_DATABASE_URL`, browser binary paths) the orchestrator will inject into the role's terminal session; ask for any value you cannot verify;
- the project's per-run test budget, if it enforces one. When the full regression estimate exceeds it, the plan splits the run into batches within budget (for example frontend, backend, E2E) and does not stall for manual approval;
- the post-merge deployment: the `devops` role's host, the deploy command or environment, the deployed revision check or health probe, and the credentials or remote access it needs. Ask the user for the deployment target and access when the project does not state them; if the project has no deployment, record that and get explicit approval to skip the stage;
- residual risks and checks you could not verify.

Ask the user to approve or change the plan, and to provide any missing access before dispatch. Write confirmed changes to `roles.json`, re-run the check and preflight, and re-send the plan. Dispatch only after explicit approval. Re-confirm when the plan or permissions change; a routine patrol tick that matches the approved plan proceeds without asking.

**Complete when:** the user has approved the plan in this conversation.

## 5. Patrol and supervision (inspector)

The inspector is resident for the whole workflow, not one round. A merge, failure, or quiet tick changes what a tick checks — pipeline supervision or branch patrol — never whether the loop runs. Keep the run's cadence (10 minutes, or hourly) between rounds and compare `origin/<source>` and `origin/<target>` against the baseline on every tick. The loop ends only when the user ends the workflow.

Keep the inspector in a persistent session (`keepOpen: true`) using the resolved adapter and the preflighted selector (`--worktree path:<project-root>` when it runs on this machine). On every patrol tick:

1. Compress context with the prompt in **Context compression**.
2. `git fetch origin`.
3. Read `origin/<source>` and `origin/<target>` commit hashes and compare them with `state.baselineFile` (default `workflows/<name>/.state/baseline.json`, not committed).
4. List open PRs with base `<target>`:

   ```bash
   gh pr list --base <target> --state open \
     --json number,title,mergeable,url,headRefName
   ```

Trigger the pipeline when either branch hash changed **or** any PR reports `CONFLICTING`. On trigger, write the new baseline first, then notify the orchestrator with the changed refs and conflicting PRs and mark the run sync-first: all in-flight work stops, the branches are synced and pushed, and only then does the affected flow re-run. If nothing changed and no conflict, stay silent.

First run (no baseline): write the current hashes; trigger only if a conflicting PR exists.

### Pipeline supervision

While a pipeline run is active — from the first dispatch in step 6 until the orchestrator reports the run idle, normally after the post-merge deployment report — the inspector also polls every 10 minutes. This poll is a phase of the resident loop. At dispatch time the orchestrator hands it each running role's handle — a terminal handle or dispatch ID on Orca, the role name on Herdr — and its own handle for stall reports.

**Handover sync.** When a role is handed over to another terminal, harness, or agent — for example `developer` moving from Codex to Claude — the orchestrator sends the new handle to the inspector before the new role's first task, and the inspector replaces the stored handle. From that moment the inspector reads and reports against the new handle only; it never polls, notifies, or waits on the old role. A handover without a handle update is a supervision defect to fix before continuing.

1. Read the live output of `developer`, `tester_pr`, and `devops` (when it is deploying). With Orca terminals, `orca terminal read --terminal <handle> --json`; keep each handle's `nextCursor` and pass it as `--cursor` on the next poll so the read returns only new output. For an Orca worker, use `orca orchestration worker-read --dispatch <dispatch_id>`. Herdr uses `herdr agent read <role> --source recent-unwrapped --lines 120`.
2. Report a stall to the orchestrator immediately when any of these holds:
   - the role is idle at a confirmation or question prompt;
   - the terminal status is `exited` and the role has not reported completion;
   - consecutive polls show no new output **and** no sign of activity: the cursor is unchanged, the status bar is static, and the visible output shows no active thinking, tool call, or token growth.
3. Judge a stall from terminal output content, not from an unchanged `nextCursor` alone. A Claude TUI can leave the cursor still while it is actively thinking, streaming, or running a tool; that is progress, not a stall. Conversely, a moving cursor with no result after repeated polls is worth a status request.
4. Include the role, its handle, the observed state, the last output lines, and how many consecutive polls it has been idle. Stay silent when the role is progressing.

If the same tick sees new commits on `origin/<source>` or `origin/<target>`, report them with the stall report (or on their own when there is no stall). Branch updates take priority: stop all in-flight work, sync first, then re-run the affected flow per **Branch priority** in step 6.

The orchestrator answers the prompt, sends the missing decision, or, for a silent role, sends a status request; if the role still produces nothing, it stops and reports per **Stop and report**. The inspector owns stall detection; the orchestrator acts on its reports. Supervision ends when the orchestrator reports the run idle; the loop then returns to branch patrol at its cadence.

## 6. Integration pipeline

Dispatch each role with the `harness`, `model`, and `effort` verified in step 3, the **Dispatch directive** with the orchestrator's literal terminal handle, and the plan the user approved. Launch terminal roles in the harness's full-access, non-interactive mode, with yolo/no-approval enabled when requested or supported, so a sandbox or approval prompt cannot stall them. Send the compression prompt before a role's first task. Run roles in order and do not advance past a failing gate; the **Failure loop** turns it green.

### Isolated worktrees

`developer` and `tester_pr` both write to the repo, so each runs in its own worktree at a distinct path (for example `orca worktree create --name <workflow>-developer` and `<workflow>-tester`; on Herdr, `herdr worktree create`). Dispatch each with that selector. Never share one checkout between them: caches, installed dependencies, database fixtures, and uncommitted state from one role corrupt the other's run. The orchestrator and inspector are read-only and may stay on the project root.

A fresh worktree contains only tracked files: ignored dependency directories (for example `node_modules`, `.venv`) and uncommitted environment files are absent. Before running any check, `developer` and `tester_pr` install or link the project's dependencies offline, following the project's documented setup. The orchestrator injects the user-approved test environment variables (for example `TEST_DATABASE_URL`, browser binary paths) into each role's terminal session at dispatch; it never writes them to a tracked file, `roles.json`, or a commit. A role that finds a dependency or variable missing reports it, and the orchestrator supplies it rather than recording an external gap.

Git allows a branch in only one worktree at a time, so `tester_pr` tests the pushed commit in its own worktree with a detached checkout of `origin/<target>` and pushes its fixes with `git push origin HEAD:<target> --force-with-lease`. The pushed PR branch is the only state the roles share.

Every task sent to `developer` includes this directive:

> Resolve every conflict directly. Do not stop or wait for confirmation because there are many conflicts, the merge is large, or resolution is tedious. Stop conflict resolution only when a required permission is missing or the same error repeats with no new information; then report the exact blocker and what you tried. Once the PR exists, push every completed fix to its branch immediately; never leave it local. Push as soon as a conflict set is resolved or a batch of fixes is finished — do not wait until the next stage. Do not duplicate QA: run only the narrow check that proves your change and leave E2E, smoke, CI, static, guardrails, and full regression to `tester_pr`.

### Branch priority

`origin/<source>` or `origin/<target>` moving invalidates work in flight. When a patrol or supervision tick sees new commits on either branch — while a run waits, a suite runs, or a gate is about to be certified — stop all in-flight work and sync before continuing:

1. `developer` fetches, merges the latest `origin/<target>` into the integration branch, merges `origin/<source>` with `--squash` (one commit, conflicts resolved once), and pushes with `--force-with-lease`. Push as soon as conflicts are resolved; never leave the sync local.
2. `tester_pr` re-runs the affected gates against the updated commit, restarting the affected stage instead of resuming a stale run.
3. Certify and merge only a commit that contains the latest `origin/<source>` and `origin/<target>`.

A gate result from a commit behind either branch is stale and does not count. "Stop all work" means let the current role reach a safe stopping point, then start no new role task and certify no gate until the sync is pushed.

1. **Branch sync** (developer). Bring `<target>` up to date by merging `origin/<source>` into it as a single squashed commit, and absorb `origin/<target>` updates with a normal merge. Git allows a branch in only one worktree, so never check out `<target>` itself — use a local integration branch from it in this role's worktree:

   ```bash
   git fetch origin
   git checkout -B ci-<target> origin/<target>   # first sync only
   git merge origin/<target>                     # absorb target updates
   git merge --squash origin/<source>            # source as one commit; resolve once
   git add -A                                    # stage resolved conflicts
   git commit -m "sync: integrate origin/<source> into <target>"
   git push origin HEAD:<target> --force-with-lease
   ```

   Resolve the final conflict set once rather than replaying every source commit; the merge is deliberate, not a way to bypass conflicts. Push immediately after resolving conflicts or finishing a batch of fixes, before starting the next step, so the PR shows progress. If the target branch is protected, report the block; do not bypass it.

2. **API integration and initial development** (`developer`). When `pipeline.apiIntegration` is `required`, replace remaining mock APIs with real backend integration; with `skip`, record that unrelated API integration was intentionally skipped. This is the initial development. Validate it with targeted checks only; do not run the suites `tester_pr` owns — E2E, smoke, CI, static, guardrails, and full regression.

3. **Create the PR** (`/pr`, `tester_pr`). As soon as the initial development is complete, push the branch and open the PR — before E2E, smoke, CI, static checks, or regression. Use the `/pr` skill when available. Every later fix goes to this same PR; never wait until the end to open it. The PR is the user's live heartbeat for telling whether the pipeline is advancing or interrupted.

4. **E2E, smoke, CI, static checks, guardrails** (`tester_pr`; `developer` fixes). Add and run E2E tests for the source branch's own features. Before running or re-running any gate, confirm the integration branch contains the latest `origin/<source>` and `origin/<target>` (**Branch priority**). Run the project's checks, and run every suite with the environment the project documents for it — test database mode, test env vars, browser binary. Test database use stays inside the approved boundaries: truncate tables as needed, but never drop the database, alter schemas outside a temporary DDL database, or touch shared or production data. Commit and push every fix to the same PR immediately with `--force-with-lease` — never plain `--force`, and never leave commits only local.

   **External gap — exact scope.** Only two things qualify: a remote service that is unreachable or answers with a terminal error (for example HTTP 410), and a credential or secret the user or project must supply that is absent after following the project's documented secret path. Record it, keep the local suite green, and report it as a recorded gap, not a pass.

   Local shortfalls are resolved locally, not recorded as external gaps: a missing package or browser runtime, a tool absent from `PATH`, a stale tool path in project docs, or an unset test environment variable. Locate, install, or set it, then run the suite. A documented absolute path (such as a Playwright install path) and a documented env var (such as a test-DB flag) are references to resolve: when the path is missing, install the tool; when a test mode is documented, use it for the required suite. If installation fails, stop per **Stop and report**.

5. **Full regression and merge** (`tester_pr`; `developer` fixes). Run the full regression suite against a commit that contains the latest `origin/<source>` and `origin/<target>`; push every fix to the same PR immediately. When the project enforces a per-run test budget and the full regression estimate exceeds it, split the run into batches within budget (for example frontend, backend, E2E), run them in sequence, and aggregate the evidence — do not stall for manual approval. Keep test database use inside the approved boundaries. Resolve guardrail blocks or conflicts until GitHub reports `MERGEABLE`. Merge only when all gates pass:

   - E2E, smoke, CI, static, and guardrail checks green, with external gaps recorded;
   - PR `MERGEABLE`;
   - full regression green.

   A gate is green only with evidence: the exact command, its pass/fail counts, and the environment used (test database mode, browser binary). `skipped`, `not run`, and a run made before the last fix do not count. The merge report cites every gate this way.

   Then squash merge:

   ```bash
   gh pr merge --squash
   ```

   Report the merged PR, check results, and any residual risk. Never merge on a partial or stale signal.

6. **Deploy** (`devops`). After the squash merge, deploy the merged `<target>` with the project's deployment procedure. Wait for the deploy to finish and verify the deployed revision (commit hash) or a health probe; record the exact command, the deployed commit, and the result. A failed deploy is a **Failure loop** item, not a completed run: report the blocker, diagnose, redeploy, and repeat until green or the user accepts a recorded deployment gap. The run is idle only after the deploy is green or the user has accepted that gap.

## Quick reference

| Gate | Evidence |
| --- | --- |
| Workbench | detection or configured adapter named |
| Config | `check_roles.py` exits 0 |
| Preflight | each role's agent, model, and effort verified on its host |
| Launch | full-access mode; status bar shows the configured model, effort, and mode |
| Review | user approved the plan and supplied missing access |
| Patrol | baseline updated, orchestrator notified; loop re-armed after every round |
| Supervision | running roles polled every 10 min; stalls judged from output content; handover handles re-pointed immediately; resident across merges |
| Dispatch | every task carries the report directive and the literal orchestrator handle; long prompts passed via file (`"$(cat ...)"`); terminal read confirms `Working` |
| Worktrees | `developer` and `tester_pr` run on separate paths; dependencies installed/linked per docs |
| Env injection | approved test env vars injected into each role session; never committed |
| Branch priority | latest `origin/<source>` and `origin/<target>` synced before any gate runs or is certified; in-flight work stopped first |
| Test DB | boundaries approved; `CREATEDB`/`SUPERUSER` verified before dispatch |
| Test budget | over-budget regression split into batches within budget |
| Branch sync | merge-based, conflicts resolved once, pushed immediately |
| API/initial dev | `apiIntegration` mode honored |
| PR | opened after initial development; every fix pushed live |
| Test split | `developer` runs targeted checks only; `tester_pr` owns E2E, smoke, CI, static, guardrails, and full regression |
| E2E/checks | E2E passing; smoke/CI/static/guardrail green; external gaps recorded; local tooling found or installed |
| Mergeable | PR `MERGEABLE` |
| Merge | full regression green; every gate cites command, counts, and environment |
| Deploy | post-merge deployment green; deployed commit or health probe verified |

## Red flags — stop

- Dispatching before resolving the workbench.
- Using Orca dispatch rules while `HERDR_ENV=1`.
- Treating Herdr as controllable outside a Herdr-managed pane.
- Silently falling back to Orca when `workbench` names another adapter.
- Starting work because `roles.json` "probably exists".
- Filling in harness/model values yourself.
- Asking for configuration values one at a time instead of the full validator list.
- Dispatching a role whose agent, model, or effort was not preflighted on its host.
- Launching a terminal role in an approval- or sandbox-prompting mode that stalls on its first command.
- Accepting a launched role whose status bar shows a fallback or default model instead of the configured one.
- Using `--worktree active` for a role on this machine.
- Substituting a host, agent, model, or worktree instead of reporting the mismatch.
- Starting the inspector or dispatching a role before the user approves the review plan.
- Dispatching work that needs database, API, or remote-login access without asking the user for it.
- Embedding credentials in `roles.json`, a task spec, or a commit.
- Patrol ticks or a role's first dispatch without the compression prompt.
- Dispatching a role without the report directive, or with no working upward channel.
- Sending `--to orchestrator` or an email instead of the orchestrator's literal terminal handle.
- Sending a terminal prompt without `--enter`; text sitting in the composer is not a dispatched task.
- Sending a long multi-line terminal prompt inline instead of via `"$(cat <task-file>)"`.
- Treating a submitted prompt as a running task without reading the terminal to confirm the role left the input line and entered Working.
- Skipping the 10-minute supervision poll while a pipeline runs.
- Waiting for a role to self-report a stall instead of reading its output.
- Stopping the inspector's loop after a merge, a failure, or a quiet tick.
- Sharing one worktree between `developer` and `tester_pr`.
- Assuming a fresh worktree already has ignored dependencies or the user's shell env vars.
- Committing test credentials or env files instead of injecting them into the role session.
- Checking out `<target>` itself in a role worktree instead of a new local integration branch; Git allows that branch in only one worktree.
- Stopping conflict resolution because there are many conflicts.
- Treating a missing local package, browser runtime, `PATH` entry, stale tool path, or unset test env var as an external gap.
- Running a required suite without the project's documented test mode (for example a test database).
- Re-running a QA-owned suite (E2E, smoke, CI, static, guardrails, full regression) in `developer` instead of leaving it to `tester_pr`.
- Finishing or certifying an in-flight gate before syncing a changed `origin/<source>` or `origin/<target>`.
- Running or re-running a `tester_pr` gate while `origin/<source>` or `origin/<target>` is ahead of the integration branch.
- Certifying a gate against a commit behind `origin/<source>` or `origin/<target>`.
- Replaying a large source history with rebase instead of a single squash merge.
- Polling or notifying the old role after a handover to another terminal or harness.
- Calling a role stalled from an unchanged `nextCursor` alone while its output shows active thinking, tool calls, or progress.
- Dropping the test database, altering schemas outside a temporary DDL database, or touching shared or production data.
- Dispatching DB-backed tests without verifying the role's `CREATEDB`/`SUPERUSER` permissions.
- Stalling for manual approval when the regression estimate exceeds the project's per-run test budget instead of batching.
- Letting a role stop at the input prompt after diagnosing a failure instead of fixing and pushing.
- Treating an external gap as a hard failure or as a pass.
- Merging with a gate marked `skipped`, `not run`, or verified before the last fix.
- Treating a silent patrol tick as a failure.
- Waiting until E2E, checks, or regression finish to open the PR.
- Opening a new PR for a later fix instead of pushing to the open one.
- Leaving a fix local instead of pushing it to the PR immediately.
- Plain `--force` instead of `--force-with-lease`.
- Merging before full regression.
- Reporting the run idle before the post-merge deployment succeeds or the user accepts a recorded deployment gap.
- Hardcoding another project's repo, branches, models, or deployment target.
