# Workbench adapters

Resolution is environment first, configuration second, Orca by default:

1. `HERDR_ENV=1` → Herdr.
2. `TERM_PROGRAM=Orca` or any `ORCA_*` environment variable → Orca.
3. `workbench` in `roles.json` → the configured adapter.
4. Otherwise → Orca.

Run `python3 scripts/detect_workbench.py <project-root> --workflow <name>` to apply this order. If the result is neither `orca` nor `herdr`, stop and ask the user how to dispatch roles; do not silently substitute Orca.

Every adapter must support: start a role, send it a task, wait for completion or blockage, read its result, keep the inspector alive, and tear down only what it created.

## Orca

- **Dispatch:** use the `/orchestration` skill (Orca workers). If it is unavailable, use the equivalent Orca CLI or worker facility; if neither exists, stop and report the gap.
- **Role settings:** apply `host`, `harness`, `model`, `effort`, and `skills` per role.
- **Inspector:** keep the worker/session open and trigger the hourly tick with Orca's scheduler or the harness's loop facility.
- **Remote host:** launch on the configured `host`; do not assume a local worker is equivalent.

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

2. **Map the configured harness to a Herdr kind.** Run `herdr agent` for the installed kind list (for example `claude`, `codex`, `gemini`, `agy`, `opencode`). Otherwise run the harness CLI in the pane with `herdr pane run`. If no kind or CLI matches, ask the user; do not guess.

3. **Start and prompt the role:**

   ```bash
   herdr agent start <role> --kind <kind> --pane <pane-id> -- <agent-args...>
   herdr agent prompt <role> "<task>" --wait --timeout 120000
   ```

4. **Inspect results and blockers:**

   ```bash
   herdr agent get <role>
   herdr agent read <role> --source recent-unwrapped --lines 120
   herdr agent wait <role> --until blocked --timeout 120000
   ```

   A timeout or `agent_prompt_stalled` does not prove the prompt was never delivered. Inspect first; do not blindly resubmit. Ask the user before answering an approval or question dialog.

5. **Isolate work in a worktree** with `herdr worktree create|open|list|remove`; do not use raw `git worktree` helpers.

6. **Inspector persistence:** keep the inspector's pane and agent alive, and drive the hourly tick with the harness's loop/scheduler or by prompting it each hour. Keep user focus in the calling pane (`--no-focus`).

7. **Remote host:** run control commands on the intended host with its explicit session. IDs and agent names are scoped to one Herdr server.

## Other workbenches

To add an adapter:

1. Define a unique detection signal (environment variable, and/or the `workbench` config fallback) and add it to `scripts/detect_workbench.py` in resolution order.
2. Document the adapter here with the five capabilities above: start, prompt, wait/read, keep-alive, teardown.
3. Update the resolution list in `SKILL.md`.

Until an adapter exists, an explicitly configured unknown workbench is a stop condition, not a reason to fall back to Orca.
