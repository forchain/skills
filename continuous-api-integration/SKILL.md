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
- **Tester/PR (`tester_pr`)** — E2E, smoke, static checks, guardrails, full regression, PR updates, and merge execution.

The resolved workbench adapter decides how roles are started, prompted, waited on, and read. Apply each role's configured `host`, `harness`, `model`, `effort`, and `skills`.

## Stop and report

When configuration and environment disagree, a needed permission is missing, or a role fails to start, stop that role and report to the user before trying anything else: name the role, its configured value, the exact error or catalog result, and the alternatives the host actually offers. Write a replacement to `roles.json` only after the user chooses it. Never substitute a host, agent, model, or worktree and continue.

## Failure loop

A conflict, failing check, or merge block after a role is running is work for the pipeline, not a stop condition: dispatch `developer` with the exact failure, then `tester_pr` to retest, and repeat until green. Report and stop only when the loop cannot progress — the same failure repeats with no new information, a permission is missing, or the user must choose.

## Context compression

Long sessions accumulate stale transcripts. Before each patrol tick and before a role's first pipeline task, send this compression prompt as a normal instruction:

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

If the file is missing or incomplete, **stop before any git or PR operation** and ask once for every value the check reports. Name all four canonical role keys — `orchestrator`, `inspector`, `developer`, `tester_pr`; treat a shorthand such as `tester` as a question to confirm as `tester_pr`, not a key to write:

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

**Complete when:** every role's `harness`, `model`, and `effort` is verified on its execution host, or the user has confirmed a replacement.

## 4. Review gate

Before starting the inspector or dispatching any role, send the user one review message and wait for explicit approval. Include:

- the workbench and adapter;
- `branches.source` → `branches.target`;
- each role's `host`, `harness`, `model`, and `effort`, with its preflight result;
- the pipeline plan: the steps that run, the `pipeline.apiIntegration` mode, and each external check with its fallback;
- the permissions the run needs — database access, API credentials, remote-host login, secret files — and which are missing; ask the user which apply when the project does not say;
- residual risks and checks you could not verify.

Ask the user to approve or change the plan, and to provide any missing access before dispatch. Write confirmed changes to `roles.json`, re-run the check and preflight, and re-send the plan. Dispatch only after explicit approval. Re-confirm when the plan or permissions change; a routine patrol tick that matches the approved plan proceeds without asking.

**Complete when:** the user has approved the plan in this conversation.

## 5. Patrol (inspector)

Keep the inspector in a persistent session (`keepOpen: true`) using the resolved adapter and the preflighted selector (`--worktree path:<project-root>` when it runs on this machine). On every hourly tick:

1. Compress context with the prompt in **Context compression**.
2. `git fetch origin`.
3. Read `origin/<source>` and `origin/<target>` commit hashes and compare them with `state.baselineFile` (default `workflows/<name>/.state/baseline.json`, not committed).
4. List open PRs with base `<target>`:

   ```bash
   gh pr list --base <target> --state open \
     --json number,title,mergeable,url,headRefName
   ```

Trigger the pipeline when either branch hash changed **or** any PR reports `CONFLICTING`. On trigger, write the new baseline first, then notify the orchestrator with the changed refs and conflicting PRs. If nothing changed and no conflict, stay silent.

First run (no baseline): write the current hashes; trigger only if a conflicting PR exists.

## 6. Integration pipeline

Dispatch each role with the `harness`, `model`, and `effort` verified in step 3 and the plan the user approved. Send the compression prompt before a role's first task. Run roles in order and do not advance past a failing gate; the **Failure loop** turns it green.

1. **Linear rebase** (developer). Bring `<target>` up to date by rebasing its commits onto `origin/<source>`:

   ```bash
   git fetch origin
   git checkout <target>
   git rebase origin/<source>
   ```

   Resolve every conflict; keep history linear with no merge commits. If the target branch is protected, report the block; do not bypass it.

2. **API integration and E2E** (`developer`, then `tester_pr`). When `pipeline.apiIntegration` is `required`, replace remaining mock APIs with real backend integration. In both modes, add and run E2E tests for the source branch's own features; with `skip`, record that unrelated API integration was intentionally skipped.

3. **Smoke, CI, static checks, guardrails** (`tester_pr`). Run the project's checks. For an external test site or required secret that is unavailable (for example HTTP 410 or a missing `.secrets/...` file), record it as an unavailable external check, keep the local suite green, and report the gap — do not treat it as a hard gate or a pass.

4. **Live PR update** (`/pr`, `tester_pr`; `developer` fixes). Commit and push continuously with `--force-with-lease` — never plain `--force`, and never leave commits only local. Use the `/pr` skill when available. Resolve guardrail blocks or conflicts until GitHub reports `MERGEABLE`.

5. **Full regression and merge** (`tester_pr`). Run the full regression suite. Merge only when all gates pass:

   - smoke/CI/static/guardrail checks green, with unavailable external checks recorded;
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
| Preflight | each role's agent, model, and effort verified on its host |
| Review | user approved the plan and supplied missing access |
| Patrol | baseline updated, orchestrator notified |
| Rebase | linear history, conflicts resolved |
| API/E2E | `apiIntegration` mode honored, E2E passing |
| Checks | smoke/CI/static/guardrail green; external gaps recorded |
| PR | `MERGEABLE`, commits pushed |
| Merge | full regression green |

## Red flags — stop

- Dispatching before resolving the workbench.
- Using Orca dispatch rules while `HERDR_ENV=1`.
- Treating Herdr as controllable outside a Herdr-managed pane.
- Silently falling back to Orca when `workbench` names another adapter.
- Starting work because `roles.json` "probably exists".
- Filling in harness/model values yourself.
- Asking for configuration values one at a time instead of the full validator list.
- Dispatching a role whose agent, model, or effort was not preflighted on its host.
- Using `--worktree active` for a role on this machine.
- Substituting a host, agent, model, or worktree instead of reporting the mismatch.
- Starting the inspector or dispatching a role before the user approves the review plan.
- Dispatching work that needs database, API, or remote-login access without asking the user for it.
- Embedding credentials in `roles.json`, a task spec, or a commit.
- Patrol ticks or dispatches without the compression prompt.
- Treating an unavailable external test dependency as a hard failure or as a pass.
- Treating a silent patrol tick as a failure.
- Merge commits or plain `--force`.
- Merging before full regression.
- Hardcoding another project's repo, branches, or models.
