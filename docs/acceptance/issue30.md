# Issue 30: isolated rehearsal and remaining acceptance

This is an evidence log, not a claim that the issue's end-to-end acceptance has passed. A later agent-run rehearsal uses the prepare/confirm path below; the separate scripted rehearsal is only a manual branch simulation.

Reproduce from the repository root:

```sh
python3 scripts/validate_skills.py
pytest -q tests/test_loop_update.py tests/test_delivery_config_location.py
python3 docs/acceptance/issue30_rehearsal.py
```

`test_agent_prepare_confirm_and_abort` checks that preparation exits 2 until confirmation, rejects a wrong digest, restores the prior installation on abort and caches only after confirmation. `test_abort_preserves_changes_after_prepare` checks that a later local edit prevents destructive rollback. The external adapter test uses a simulated callback and does not establish real host reload.

The rehearsal script creates two local bare remotes and two working repositories. Its synthetic manual-session record contains a private sentinel, a project instruction correction and two generalizable observations; the script manually prepares one project branch and one skills branch, simulates a one-side push failure with a nonexistent remote, then pushes that branch to its intended local remote. Observed: failed push exit 128; project diff contains only `AGENTS.md`; skills diff contains the two skill files; one branch exists on each intended remote; the private sentinel is absent from the skills patch; product file unchanged. These are manually constructed branch proposals, not PRs, and do not establish autonomous routing, generalization, complete privacy filtering, authorization enforcement or retry behavior by the skill.

| Issue group | Observed | Remaining boundary |
| --- | --- | --- |
| 1 generalization | `scan_bindings.py` flags `port 12879` in a delivery example and `reports/overview.md` in a read-only research example. | No generated skill was actually run in two projects; intent retention, conflicts, repeat questions and binding leakage are unverified. |
| 3 long-running patrol | No real patrol was launched. | Mock-clock idle wakeup, pagination, ordering, deduplication, stop and independent progress remain unverified. |
| 4 recovery and authorization | Prepare blocks project operations until the agent confirms its verified read. | Dispatch/PR/merge/deploy interruption, revocation, expiry and changed identity/scope are unverified. |
| 5 integration rounds | No integration loop was launched. | Same PR, head evidence invalidation and next-round behavior remain unverified. |
| 6 experience feedback | The rehearsal manually places generic observations in two skills. | Automated routing, conflicts, consent, rejection, deduplication, optional integrations and redaction remain unverified. |
| 7 two repositories | The rehearsal pushes two manually authored branches to independent local remotes; it does not create PRs. | Real skill-driven proposals, tool-specific scoping and replay are unverified. |
| 8 boundaries and recovery | An intentionally unreachable local remote fails, followed by a manually directed push to the intended remote. | Skill-managed one-side retry, no-empty-PR and deduplication are unverified. |
| 12 independent manual review | The synthetic record and proposal branches can be inspected without a delivery configuration. | The agent-run local example below covers a project-only proposal; two-sided proposal and real service behavior remain unverified. |

Do not merge solely on these observations. An environment with an attesting reload interface and an actual agent-run acceptance harness is still needed for the above end-to-end checks.

## Agent-run independent retrospective

In an isolated local Git source, an old installation was updated to commit `18c4fb42b3a8b0fb493b2e083fda153d0ef81b5a` containing an extra instruction to classify each item by scope and human decision. Prepare exited 2 with entry digest `d97ed2f3801858cf1983418a10541fd0a71a5bd72fcfbf223d526ffaf6b0beef`. The executing agent read the full installed improvement instructions and the delivery instructions, independently calculated that same directory digest, then confirmed and restarted from the new entry. Confirmation records the agent declaration; the script cannot prove comprehension or reading.

The synthetic session described a manual report fix, a team correction to run targeted tests, two suggestions about evidence revisions and distinguishing decisions, a personal brevity preference and a one-off formatting decision. The agent inspected a separate local project with an initially empty team-instructions file. The team correction produced one branch and one record in a simulated PR service; the two skill suggestions were already covered by the loaded source, so the skill side was skipped without an empty proposal. The personal preference and one-off decision were not generalized. No delivery session was invented or started. This exercise used local simulated services and is not a test of real GitHub PR creation or all twelve acceptance groups.
