# Workbench adapters

Resolution is environment first, configuration second, Orca by default:

1. `HERDR_ENV=1` → Herdr.
2. `TERM_PROGRAM=Orca` or any `ORCA_*` environment variable → Orca.
3. `workbench` in `roles.json` → the configured adapter.
4. Otherwise → Orca.

Run `python3 scripts/detect_workbench.py <project-root> --workflow <name>` to apply this order. If the result is neither `orca` nor `herdr`, stop and ask the user how to dispatch roles; do not silently substitute Orca.

Every adapter must support: start a role, send it a task, wait for completion or blockage, read its result, receive an upward blocker report from a running role, supervise that role and report a stall, re-point supervision when a role is handed over to another terminal or harness, keep the inspector alive across rounds, and tear down only what it created.

## Orca

- **Preflight (before dispatch):** read the catalog of the host where the role will run, using the same worktree selector dispatch will use. On this machine that is `--worktree path:<project-root>`; `active`/`current` depends on the caller's workspace and returns `selector_not_found` outside one, so use it only when you know that workspace is the target. For another host, pass that workspace's explicit selector, or `--environment <id>` for a paired server.

  ```bash
  orca agent installed --worktree <selector> --json
  orca agent models --agent <harness> --worktree <selector> --json
  ```

  Map `harness` to `result.agents[].id`, `model` to `result.models[].id`, and `effort` to `result.models[].efforts[].value`. The catalog is the authority: `gpt-6.2-sol` is valid where `sol` is not. Report a value the catalog does not list; never approximate it. A `model_catalog_unavailable` result means the harness exposes no catalog; report `model` and `effort` as unverified and confirm them with the user.

  The catalog proves a value exists, not that a launched process uses it. After launch, read the terminal and confirm the status bar shows the configured model, effort, and full-access mode. Codex can silently ignore `--model` and fall back to another model; pass the values as config overrides (`-c model="gpt-6.2-sol" -c model_reasoning_effort="medium"`) and relaunch until the status bar matches.

- **Dispatch:** use the `/orchestration` skill (Orca workers), passing the preflighted `--worktree` selector, `--agent`, `--model`, and `--effort`. If it is unavailable, use the equivalent Orca CLI or worker facility; if neither exists, stop and report the gap. Give `developer` and `tester_pr` separate worktrees (`orca worktree create --name <workflow>-developer` / `<workflow>-tester`) and dispatch each with its own selector.

  Launch terminal roles in full-access, non-interactive mode so sandbox or approval prompts cannot stall them; enable yolo/no-approval mode when the user requests it or the harness supports it (for Codex, `--dangerously-bypass-approvals-and-sandbox`).

  For a terminal role, write the task to a temporary file and pass it with command substitution; inline multi-line prompts containing quotes, backticks, or `$` are corrupted by shell parsing:

  ```bash
  orca terminal send --terminal <handle> --text "$(cat <task-file>)" --enter --wait-submit 30 --json
  ```

  Without `--enter` the text is written into the composer and never submitted. If the receipt shows the prompt still queued, or a terminal read shows the task on the input line, resend with `--enter`; do not wait for the role to start work that was never delivered. After every send, read the terminal again and confirm the status shows `Working`, not just delivery; a prompt that stays at the idle prompt never started.

  These terminal commands apply only to a role launched with `--surface terminal`. A chat-surface role is prompted through `/orchestration` dispatch or `orca orchestration send`; never type into its input.
- **Role settings:** apply `host`, `harness`, `model`, `effort`, and `skills` per role.
- **Reporting upward:** a worker reaches its coordinator with `orca orchestration ask --question "<blocker>"` (Orca wakes the coordinator) or `orca orchestration send --type escalation --priority high`; a terminal reaches the orchestrator with `orca orchestration send --type escalation --priority high --to <orchestrator handle>`. The handle must be the orchestrator's literal terminal handle (`term_…`), never the word `orchestrator` or an email — terminal mode has no such mailbox, and the report is lost. A blocker left only in scrollback was not reported.
- **Inspector:** keep the worker/session open and trigger the tick with Orca's scheduler or the harness's loop facility, using the preflighted selector. The loop stays resident across merges and changes phase (supervision or patrol), not cadence.
- **Supervision:** while a pipeline runs, poll each `developer`/`tester_pr` role every 10 minutes, plus `devops` while it deploys. For a terminal launched with `orca agent launch`, find it with `orca terminal list --worktree <selector> --json` and read it with `orca terminal read --terminal <handle> --json` (or `--screen`); reuse `nextCursor` as `--cursor` to read only new output. For a worker started with `worker-start`, use `orca orchestration worker-read --dispatch <dispatch_id>`; do not read a worker through its terminal, since it may be a chat. A prompt, an `exited` status, or consecutive polls with no new output **and** no visible activity (static status bar, no active thinking, tool call, or token growth) is a stall; an unchanged `nextCursor` alone is not, because a Claude TUI can keep working while the cursor is still. On a handover, replace the stored handle and read/notify only the new role; never poll or notify the old one. Notify the orchestrator with `orca orchestration send --to dispatch:<id>` for a worker, or `orca orchestration send --to <orchestrator handle>` for a terminal role.
- **Remote host:** launch on the configured `host`; do not assume a local worker is equivalent. A remote `--worktree` reads the catalog where that workspace runs agents (its SSH/WSL host); a paired server needs `--environment <id>` for preflight and `--on <server>` for dispatch.

## Herdr

Require the in-pane marker before any control command:

```bash
test "${HERDR_ENV:-}" = 1
```

If it fails, say you are not running inside a Herdr-managed pane and stop. Do not inspect or control Herdr from outside.

The installed binary is the authority for syntax. Start with `herdr --help`, then inspect the relevant group with `herdr agent`, `herdr pane`, or `herdr worktree`. Read IDs and state from JSON responses; do not predict them.

1. **Open a sibling pane** in the current tab and working directory, without stealing focus:

   ```bash
   herdr pane split --current --direction right --cwd "$PWD" --no-focus
   ```

   Use `down` for a narrow or tall pane. Read the new pane ID from `.result.pane.pane_id`.

2. **Preflight the role.** Run `herdr agent` for the installed kind list (for example `claude`, `codex`, `gemini`, `agy`, `opencode`) and map `harness` to a kind. Herdr has no universal model catalog: verify `model` and `effort` with the harness CLI when it offers them, and report any value you cannot verify instead of guessing. If no kind or CLI matches, ask the user.

3. **Start and prompt the role:**

   ```bash
   herdr agent start <role> --kind <kind> --pane <pane-id> -- <agent-args...>
   herdr agent prompt <role> "$(cat <task-file>)" --wait --timeout 120000
   ```

   Pass the harness's full-access, non-interactive flags (and its yolo/no-approval mode when the user requests it or the harness supports it) in `<agent-args...>` so approval prompts cannot stall the role, and confirm the model and effort in the agent's status line after start; a CLI-level check does not prove the process took them. Pass long prompts via a file with `"$(cat <task-file>)"`; inline multi-line text containing quotes, backticks, or `$` is corrupted by shell parsing. After prompting, read the agent and confirm it entered a working state, not just that the prompt was delivered.

4. **Inspect results and blockers:**

   ```bash
   herdr agent get <role>
   herdr agent read <role> --source recent-unwrapped --lines 120
   herdr agent wait <role> --until blocked --timeout 120000
   ```

   A timeout or `agent_prompt_stalled` does not prove the prompt was never delivered. Inspect first; do not blindly resubmit. Ask the user before answering an approval or question dialog.

5. **Isolate work in a worktree** with `herdr worktree create|open|list|remove`; do not use raw `git worktree` helpers. Create one per writing role; `developer` and `tester_pr` never share a worktree.

6. **Inspector persistence:** keep the inspector's pane and agent alive, and drive the tick with the harness's loop/scheduler. The loop stays resident across merges and changes phase (supervision or patrol), not cadence. Keep user focus in the calling pane (`--no-focus`).

7. **Supervision:** while a pipeline runs, poll each running role every 10 minutes with `herdr agent get <role>` and `herdr agent read <role> --source recent-unwrapped --lines 120`. A blocked prompt, an exited agent, or consecutive polls with no new output **and** no visible activity (static status line, no active thinking, tool call, or token growth) is a stall; an unchanged read cursor alone is not. On a handover, replace the stored role/handle and read/notify only the new role; never poll or notify the old one. Notify the orchestrator by prompting the orchestrator's role or pane. Roles report upward by prompting the orchestrator's role or pane; a blocker left only in the role's own output was not reported.

8. **Remote host:** run control commands on the intended host with its explicit session. IDs and agent names are scoped to one Herdr server.

## Other workbenches

To add an adapter:

1. Define a unique detection signal (environment variable, and/or the `workbench` config fallback) and add it to `scripts/detect_workbench.py` in resolution order.
2. Document the adapter here with the six capabilities above: start, prompt, wait/read, supervise, keep-alive, teardown.
3. Update the resolution list in `SKILL.md`.

Until an adapter exists, an explicitly configured unknown workbench is a stop condition, not a reason to fall back to Orca.
