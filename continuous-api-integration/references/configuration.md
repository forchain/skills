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
| `roles` | yes | Object keyed by canonical role name. |
| `roles.<name>.label` | no | Human-readable responsibility. |
| `roles.<name>.host` | no | Execution machine; default `local`. |
| `roles.<name>.harness` | yes | Runtime such as `codex`, `codebuddy`, or another harness. |
| `roles.<name>.model` | yes | Model name for that role. |
| `roles.<name>.effort` | yes | Reasoning effort for that role. |
| `roles.<name>.skills` | no | Skills the role should load, e.g. `["/orchestration"]`. Omit to let the agent decide. |
| `roles.<name>.keepOpen` | no | Set `true` only for the inspector so its scheduled session persists. |

Required roles: `orchestrator`, `inspector`, `developer`, `tester_pr`. The validator reports every missing role or field.

## Guided setup

When validation fails, pause and ask the user:

1. "Which branch is the source (prototype), and which is the target (integration)?"
2. For each role: "Which host, harness, model, and effort should it use? Any skills to load?"
3. Confirm the inspector should stay open for hourly patrol.

Then write the confirmed values into `roles.json` and re-run:

```bash
python3 scripts/check_roles.py <project-root> --workflow <name>
```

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
  "roles": {
    "orchestrator": {
      "label": "Dispatch, gates, and reporting",
      "host": "local",
      "harness": "antigravity",
      "model": "default",
      "effort": "medium",
      "skills": ["/orchestration"]
    },
    "inspector": {
      "label": "Hourly branch and PR patrol",
      "host": "local",
      "harness": "codebuddy",
      "model": "default",
      "effort": "medium",
      "skills": [],
      "keepOpen": true
    },
    "developer": {
      "label": "Rebase, API integration, and fixes",
      "host": "workstation",
      "harness": "codex",
      "model": "sol",
      "effort": "medium",
      "skills": []
    },
    "tester_pr": {
      "label": "E2E, checks, regression, PR, and merge",
      "host": "workstation",
      "harness": "codex",
      "model": "luna",
      "effort": "medium",
      "skills": ["/pr"]
    }
  }
}
```

## Notes

- `<name>` is the workflow directory name passed to `--workflow`; it defaults to `continuous-api-integration`.
- `workbench` is only a fallback. The skill detects `HERDR_ENV=1` or Orca environment markers first, and uses `orca` when neither is present and no value is configured.
- Add the state directory to the target project's `.gitignore`.
- If the project uses protected target branches, record how the team expects updates to land; never bypass protection.
- The configuration belongs to the target project, not to this skill. Do not commit project-specific values here.
