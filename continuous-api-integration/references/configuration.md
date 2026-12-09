# Configuration

The workflow is configured per project in `workflows/<name>/roles.json`. Create the directory if it does not exist; `templates/roles.json` is a starting point.

## Schema

| Field | Required | Meaning |
| --- | --- | --- |
| `workflow` | no | Workflow name; match the directory name when set. |
| `description` | no | One-line goal for this project's integration. |
| `workbench` | no | Fallback adapter when auto-detection fails: `orca` or `herdr`. Default `orca`. Auto-detection wins; see `references/workbenches.md`. |
| `branches.source` | yes | Prototype/source branch that receives new work. |
| `branches.target` | yes | Integration/target branch that the pipeline keeps aligned. |
| `state.baselineFile` | no | Path for patrol baselines. Default `workflows/<name>/.state/baseline.json`. Keep it out of version control. |
| `pipeline.apiIntegration` | no | `required` (default) or `skip`: whether to replace mocks with real backend integration. `skip` still runs the branch's own E2E. |
| `roles` | yes | Object keyed by canonical role name. |
| `roles.<name>.label` | no | Human-readable responsibility. |
| `roles.<name>.host` | no | Execution machine; default `local`. |
| `roles.<name>.harness` | yes | Runtime such as `codex`, `codebuddy`, or another harness. |
| `roles.<name>.model` | yes | Model name for that role. |
| `roles.<name>.effort` | yes | Reasoning effort for that role. |
| `roles.<name>.skills` | no | Skills the role should load, e.g. `["/orchestration"]`. Omit to let the agent decide. |
| `roles.<name>.keepOpen` | no | Set `true` only for the inspector so its patrol and supervision session persists. |

Required roles: `orchestrator`, `inspector`, `developer`, `tester_pr`, `devops`. These keys are exact; confirm a shorthand such as `tester` as `tester_pr`, or `deploy`/`ops` as `devops`, before writing it. The validator reports every missing role or field and suggests the closest canonical key for an unknown one. When the project has no deployment, still configure `devops` and record the skip in the approved review plan.

## Guided setup

When validation fails, pause and ask once, in a single message that names every value `check_roles.py` reported. A ready-to-send shape:

> `workflows/<name>/roles.json` is missing: <the validator's list>.
>
> 1. Which branch is the source (prototype), and which is the target (integration)?
> 2. For each role — `orchestrator`, `inspector`, `developer`, `tester_pr`, `devops` — which host, harness, model, and effort should it use? `host` defaults to `local`; list any `skills` to load.
> 3. Should the inspector stay open for hourly patrol and 10-minute pipeline supervision?
> 4. Should this branch integrate mocks to real APIs, or skip that step (`pipeline.apiIntegration`)?
> 5. After the merge, what deployment command or environment should `devops` run, and what credentials or remote access does it need?

When the user answers with a shorthand role (`tester`) or a short model (`sol`), confirm the canonical role and look up the provider model ID on the target host with `orca agent models` before writing either value.

Then write the confirmed values into `roles.json` and re-run:

```bash
python3 scripts/check_roles.py <project-root> --workflow <name>
```

Run the preflight in `references/workbenches.md` before dispatch.

Do not fill gaps with guesses, defaults other than `host: local`, or values copied from another project.

## Example

```json
{
  "workflow": "continuous-api-integration",
  "description": "Keep the integration branch aligned with the prototype, replace mocks with real APIs, and merge only after full regression.",
  "workbench": "orca",
  "branches": {
    "source": "prototype",
    "target": "integration"
  },
  "state": {
    "baselineFile": "workflows/continuous-api-integration/.state/baseline.json"
  },
  "pipeline": {
    "apiIntegration": "required"
  },
  "roles": {
    "orchestrator": {
      "label": "Dispatch, gates, and reporting",
      "host": "local",
      "harness": "antigravity",
      "model": "gemini-4-neon",
      "effort": "medium",
      "skills": ["/orchestration"]
    },
    "inspector": {
      "label": "Hourly patrol and 10-minute pipeline supervision",
      "host": "local",
      "harness": "codebuddy",
      "model": "default",
      "effort": "medium",
      "skills": [],
      "keepOpen": true
    },
    "developer": {
      "label": "Branch sync, API integration, and fixes",
      "host": "workstation",
      "harness": "codex",
      "model": "gpt-6.2-sol",
      "effort": "medium",
      "skills": []
    },
    "tester_pr": {
      "label": "E2E, checks, regression, PR, and merge",
      "host": "workstation",
      "harness": "codex",
      "model": "gpt-6-luna",
      "effort": "medium",
      "skills": ["/pr"]
    },
    "devops": {
      "label": "Post-merge deployment and verification",
      "host": "workstation",
      "harness": "codex",
      "model": "gpt-6-luna",
      "effort": "medium",
      "skills": []
    }
  }
}
```

The model IDs above are examples from one host. Confirm them on the target host with `orca agent models`; provider IDs differ by host and are not the `sol`/`luna` shorthand. `codebuddy` may return `model_catalog_unavailable`; treat its `model` and `effort` as unverified and confirm them with the user.

## Notes

- `<name>` is the workflow directory name passed to `--workflow`; it defaults to `continuous-api-integration`.
- `harness` is the agent ID that `orca agent installed` prints (for example `codex` or `codebuddy`), not a display name.
- `model` and `effort` come from `orca agent models --agent <harness>` on the role's host. `effort` is model-specific.
- `pipeline.apiIntegration: "skip"` suits a feature-only branch that must stay aligned with the target without integrating unrelated APIs; the branch's own E2E still runs. Use a separate `<name>` workflow config for a branch with a different integration scope; the review gate can override the mode for a run.
- Keep credentials and access tokens out of `roles.json`. The review gate asks the user for database, API, and remote-host access before dispatch.
- Test environment variables are injected into each role's terminal session at dispatch and are never stored in `roles.json` or committed. The review gate asks for values you cannot verify.
- Test budget and database boundaries come from the project's own docs. The skill batches an over-budget regression within budget and enforces the approved truncation/DDL limits; they are not configuration keys here.
- `developer` and `tester_pr` are dispatched into separate worktrees; worktree paths are created per run and are not stored in `roles.json`. A fresh worktree has no ignored dependencies or uncommitted env files, so each role installs or links them per project docs.
- `devops` runs after the squash merge. The deploy command, environment, and revision check come from the project's docs; credentials and remote access are requested at the review gate and never stored in `roles.json`.
- `workbench` is only a fallback. The skill detects `HERDR_ENV=1` or Orca environment markers first, and uses `orca` when neither is present and no value is configured.
- Add the state directory to the target project's `.gitignore`.
- If the project uses protected target branches, record how the team expects updates to land; never bypass protection.
- The configuration belongs to the target project, not to this skill. Do not commit project-specific values here.
