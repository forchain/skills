# Issue 30: isolated rehearsal and remaining acceptance

This is an evidence log, not a claim that the issue's end-to-end acceptance has passed. The current host has no verified reload interface. The first invocation gate therefore blocks before project actions; there is no live delivery or improvement session in the results below.

Reproduce from the repository root:

```sh
python3 scripts/validate_skills.py
pytest -q tests/test_loop_update.py tests/test_delivery_config_location.py
python3 docs/acceptance/issue30_rehearsal.py
```

`test_no_host_reload_blocks_before_installation_or_state_write` uses a temporary source Git repository, a changed upstream skill, an installed old copy and a separate project. Without `--reload-command`, the updater exits nonzero before creating state or changing either the installation or the project. The other updater test uses a deliberately simulated host callback; it does not establish real host reload.

The rehearsal script creates two local bare remotes and two working repositories. Its synthetic manual-session record contains a private sentinel, a project instruction correction and two generalizable observations; the script manually prepares one project branch and one skills branch, simulates a one-side push failure with a nonexistent remote, then pushes that branch to its intended local remote. Observed: failed push exit 128; project diff contains only `AGENTS.md`; skills diff contains the two skill files; one branch exists on each intended remote; the private sentinel is absent from the skills patch; product file unchanged. These are manually constructed branch proposals, not PRs, and do not establish autonomous routing, generalization, complete privacy filtering, authorization enforcement or retry behavior by the skill.

| Issue group | Observed | Remaining boundary |
| --- | --- | --- |
| 1 generalization | `scan_bindings.py` flags `port 12879` in a delivery example and `reports/overview.md` in a read-only research example. | No generated skill was actually run in two projects; intent retention, conflicts, repeat questions and binding leakage are unverified. |
| 3 long-running patrol | No real patrol was launched. | Mock-clock idle wakeup, pagination, ordering, deduplication, stop and independent progress remain unverified. |
| 4 recovery and authorization | The missing-host prerequisite blocks before project operations. | Dispatch/PR/merge/deploy interruption, revocation, expiry and changed identity/scope are unverified. |
| 5 integration rounds | No integration loop was launched. | Same PR, head evidence invalidation and next-round behavior remain unverified. |
| 6 experience feedback | The rehearsal manually places generic observations in two skills. | Automated routing, conflicts, consent, rejection, deduplication, optional integrations and redaction remain unverified. |
| 7 two repositories | The rehearsal pushes two manually authored branches to independent local remotes; it does not create PRs. | Real skill-driven proposals, tool-specific scoping and replay are unverified. |
| 8 boundaries and recovery | An intentionally unreachable local remote fails, followed by a manually directed push to the intended remote. | Skill-managed one-side retry, no-empty-PR and deduplication are unverified. |
| 12 independent manual review | The synthetic record and proposal branches can be inspected without a delivery configuration. | A real improvement-loop invocation cannot pass the host reload gate here; no skill-generated PR or independently inferred decision is claimed. |

Do not merge solely on these observations. An environment with an attesting reload interface and an actual agent-run acceptance harness is still needed for the above end-to-end checks.
