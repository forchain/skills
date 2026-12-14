# Personal Agent Skills

This repository stores personal skills for Codex and other agent runtimes.

## Skills

<!-- SKILLS_TABLE_START -->
| Skill | Purpose |
| --- | --- |
| `blackbox-acceptance-gate` | Gate changes through approved criteria, isolated black-box testing, verifiable evidence, and a traceable verdict. |
| `caddy-cloudflare-deploy` | Deploy a dockerized app behind an existing Caddy + Cloudflare on a jump-host VPS, with staged end-to-end verification. |
| `career-agent` | Maintain career memory and generate grounded job-search materials. |
| `delivery-loop` | Run one recurring delivery pipeline fed by configurable task sources — assigned issues, issue-comment feedback, or source-to-target branch integration — with role-based dispatch, live draft PRs, real-database regression, squash merges, and verified deployments, remembering the project's configuration across runs. |
| `git-period-report` | Generate weekly, monthly, or custom-period reports from Git history and final-state diffs. |
| `hermes-gateway-repair` | Script-first watchdog, repair tool, and self-upgrading workflow for Hermes Agent gateway startup, mirror, and launchd failures. |
| `improvement-loop` | Review practice and propose scoped project and shared-skill improvements, or generalize an existing workflow by intent. |
| `link-agents-skills` | Symlink universal agent skills from standard hub (`~/.agents/skills`) to agent directories with conflict resolution. |
| `mhtml-to-markdown` | Convert Weibo articles saved as .mhtml or .mht to Markdown with local images. |
| `pr-tag-release` | Automate PR merge tagging (`v<Major>.<Merged_PR_Count>.<commits>`), GitHub Releases, and legacy tag overwrite. |
| `repair-git-history` | Audit and safely repair Git identities, messages, tags, and release history. |
<!-- SKILLS_TABLE_END -->

## Install

Install a skill with the Skills CLI:

```bash
npx skills add forchain/skills@git-period-report -g -y
```

## Upgrade

`autonomous-delivery-loop` is now `delivery-loop`; `workflow-generalizer` is now `improvement-loop`. Replace the old installed entry rather than running both copies. Existing delivery configuration and state remain associated with their workflow identifier; inspect conflicting configurations before choosing one.

## Repository Layout

Each skill lives in its own top-level directory:

```text
skill-name/
  SKILL.md
  agents/openai.yaml
  scripts/
  references/
  assets/
```

Only include files that support the skill directly. Put repository-level documentation and automation at the root.

## Validate

Run the repository validator before pushing changes:

```bash
python3 scripts/validate_skills.py
```

To automatically synchronize the skills table in `README.md`:

```bash
python3 scripts/validate_skills.py --sync
```

Individual skills can also be checked with Codex's skill-creator validator:

```bash
python3 /Users/tonyoutlier/.codex/skills/.system/skill-creator/scripts/quick_validate.py git-period-report
```

## Agent Guidelines

See [AGENTS.md](AGENTS.md) for repository-level rules and iron laws, including GitHub account resolution from `remote.origin.url`.
