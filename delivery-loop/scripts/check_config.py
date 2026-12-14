#!/usr/bin/env python3
"""Validate the autonomous delivery loop's unified project configuration.

Usage:
    python3 check_config.py [project-root] [--workflow NAME] [--json]

Exit 0 when the configuration is complete and usable; 1 otherwise. The script
checks shape only. It does not run the configured commands or verify access.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

from config_location import defaults_path, merge_defaults, resolve

CANONICAL_ROLES = (
    "orchestrator",
    "inspector",
    "implementer",
    "verifier",
    "releaser",
    "deployer",
)
KNOWN_SOURCES = ("assigned-issues", "issue-comments", "branch-sync")
SOURCE_DEFAULT_INTERVAL = {
    "assigned-issues": 10,
    "issue-comments": 10,
    "branch-sync": 60,
}
ENGINES = {"auto", "orca", "herdr", "claude", "inline"}
INLINE_DEFAULT_ROLES = {"orchestrator", "releaser", "deployer"}


def config_path(project: Path, workflow: str) -> Path:
    return project / ".claude" / "pipelines" / workflow / "config.json"


def legacy_configs(project: Path, workflow: str) -> list[Path]:
    candidates = [
        project / ".claude" / "pipelines" / "delivery-loop" / "config.json",
        project / "workflows" / workflow / "roles.json",
    ]
    candidates.extend(sorted((project / "workflows").glob("*/roles.json")))
    seen: list[Path] = []
    for path in candidates:
        if path.is_file() and path not in seen:
            seen.append(path)
    return seen


def load_config(path: Path) -> tuple[dict | None, list[str]]:
    if not path.exists():
        return None, [f"missing config: {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report the parse failure verbatim
        return None, [f"invalid JSON in {path}: {exc}"]
    if not isinstance(data, dict):
        return None, [f"{path}: top-level value must be an object"]
    return data, []


def get(data: dict, dotted: str, default=None):
    current = data
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def non_empty_string(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def positive_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def text_list(value) -> bool:
    return isinstance(value, list) and all(non_empty_string(item) for item in value)


def issue_list(value) -> bool:
    return isinstance(value, list) and bool(value) and all(
        positive_int(item) for item in value
    )


def effective_engine(role: dict, name: str) -> str:
    engine = role.get("engine")
    if isinstance(engine, str) and engine.strip():
        return engine.strip()
    return "inline" if name in INLINE_DEFAULT_ROLES else "auto"


def validate_source(source: object, index: int, target: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    prefix = f"sources[{index}]"

    if not isinstance(source, dict):
        return [f"{prefix} must be an object"], warnings

    source_type = source.get("type")
    if source_type not in KNOWN_SOURCES:
        errors.append(
            f"{prefix}.type must be one of {', '.join(KNOWN_SOURCES)}"
        )
        return errors, warnings

    enabled = source.get("enabled", True)
    if not isinstance(enabled, bool):
        errors.append(f"{prefix}.enabled must be a boolean")
        enabled = True

    interval = source.get("intervalMinutes", SOURCE_DEFAULT_INTERVAL[source_type])
    if not positive_int(interval):
        errors.append(f"{prefix}.intervalMinutes must be a positive integer")

    if not enabled:
        return errors, warnings

    if source_type == "assigned-issues":
        assignee = source.get("assignee", "@me")
        if not non_empty_string(assignee):
            errors.append(f"{prefix}.assignee must be text")
        ignore_labels = source.get("ignoreLabels")
        if ignore_labels is not None and not text_list(ignore_labels):
            errors.append(f"{prefix}.ignoreLabels must be a list of strings")
        rollup = source.get("rollupIssues")
        if rollup is not None and not (
            isinstance(rollup, list) and all(positive_int(item) for item in rollup)
        ):
            errors.append(f"{prefix}.rollupIssues must be a list of issue numbers")

    elif source_type == "issue-comments":
        issues = source.get("issues")
        if not issue_list(issues):
            errors.append(
                f"{prefix}.issues must be a non-empty list of issue numbers"
            )
        ignore_authors = source.get("ignoreAuthors")
        if ignore_authors is not None and not text_list(ignore_authors):
            errors.append(f"{prefix}.ignoreAuthors must be a list of strings")

    elif source_type == "branch-sync":
        source_branch = source.get("source")
        if not non_empty_string(source_branch):
            errors.append(f"{prefix}.source is required")
        elif non_empty_string(target) and source_branch.strip() == target.strip():
            errors.append(f"{prefix}.source must differ from branches.target")
        mode = source.get("apiIntegration")
        if mode is not None and mode not in ("required", "skip"):
            errors.append(f'{prefix}.apiIntegration must be "required" or "skip"')

    return errors, warnings


def validate(data: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    version = data.get("version")
    if version is not None and not positive_int(version):
        errors.append("version must be a positive integer")

    target = get(data, "branches.target")
    if not non_empty_string(target):
        errors.append("branches.target is required")

    for key in ("workPrefix.fix", "workPrefix.feature", "integrationPrefix"):
        value = get(data, f"branches.{key}")
        if value is not None and not non_empty_string(value):
            errors.append(f"branches.{key} must be text")

    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources is required and must be a non-empty array")
    else:
        enabled_count = 0
        for index, source in enumerate(sources):
            source_errors, source_warnings = validate_source(source, index, target)
            errors.extend(source_errors)
            warnings.extend(source_warnings)
            if isinstance(source, dict) and source.get("enabled", True) is True:
                enabled_count += 1
        if enabled_count == 0:
            errors.append("at least one source must be enabled")

    roles = data.get("roles", {})
    if not isinstance(roles, dict):
        errors.append("roles is required and must be an object")
    else:
        for name in CANONICAL_ROLES:
            role = roles.get(name, {"engine": "inline"})
            if not isinstance(role, dict):
                errors.append(f"roles.{name} (missing role)")
                continue
            engine = effective_engine(role, name)
            if engine not in ENGINES:
                errors.append(
                    f"roles.{name}.engine must be one of {', '.join(sorted(ENGINES))}"
                )
                continue
            if engine == "inline":
                continue
            if not non_empty_string(role.get("harness")):
                errors.append(f"roles.{name}.harness is required unless engine is inline")
            if not non_empty_string(role.get("effort")):
                errors.append(f"roles.{name}.effort is required unless engine is inline")
            host = role.get("host")
            if host is not None and not non_empty_string(host):
                errors.append(f"roles.{name}.host must be text")
        for name in roles:
            if name in CANONICAL_ROLES:
                continue
            suggestion = difflib.get_close_matches(name, CANONICAL_ROLES, n=1, cutoff=0.5)
            detail = (
                f'unknown role; did you mean "{suggestion[0]}"?'
                if suggestion
                else "unknown role"
            )
            errors.append(
                f"roles.{name} ({detail} Canonical roles: {', '.join(CANONICAL_ROLES)})"
            )

    page_testing = get(data, "testing.pageRegression", True)
    if not isinstance(page_testing, bool):
        errors.append("testing.pageRegression must be a boolean")
    if page_testing and get(data, "testing.database", "real") != "real":
        errors.append("testing.database must be real for page regression")

    port_range = get(data, "testing.portRange", [10001, 10010])
    if (
        not isinstance(port_range, list)
        or len(port_range) != 2
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in port_range)
        or port_range[0] < 1
        or port_range[1] > 65535
        or port_range[0] > port_range[1]
    ):
        errors.append(
            "testing.portRange must be [start, end] with 1 <= start <= end <= 65535"
        )

    if not non_empty_string(get(data, "testing.commands.static")):
        errors.append("testing.commands.static is required")
    if not non_empty_string(get(data, "testing.commands.regression")):
        errors.append("testing.commands.regression is required")
    if page_testing and not non_empty_string(get(data, "testing.browser", "ego-browser")):
        errors.append("testing.browser is required")
    if not non_empty_string(get(data, "testing.regressionDir", "tests/regression")):
        errors.append("testing.regressionDir is required")

    for key in ("preflight", "targeted"):
        value = get(data, f"testing.commands.{key}")
        if value is not None and not isinstance(value, str):
            errors.append(f"testing.commands.{key} must be text")

    full_paths = get(data, "testing.fullRegressionPaths", [])
    if not isinstance(full_paths, list) or not all(
        non_empty_string(path) for path in full_paths
    ):
        errors.append(
            "testing.fullRegressionPaths must be a list of non-empty path strings"
        )

    max_run = get(data, "testing.maxRunSeconds", 0)
    if (
        not isinstance(max_run, int)
        or isinstance(max_run, bool)
        or max_run < 0
    ):
        errors.append(
            "testing.maxRunSeconds must be a non-negative integer (0 = no limit)"
        )

    per_item = get(data, "deploy.perItem", True)
    if not isinstance(per_item, bool):
        errors.append("deploy.perItem must be a boolean")

    deploy = get(data, "deploy.environments", [])
    if deploy is None:
        errors.append(
            "deploy.environments is required; use [] only with explicit approval to skip deployment"
        )
    elif not isinstance(deploy, list):
        errors.append("deploy.environments must be an array")
    else:
        for index, environment in enumerate(deploy):
            if not isinstance(environment, dict):
                errors.append(f"deploy.environments[{index}] must be an object")
                continue
            for key in ("name", "command", "verify"):
                if not non_empty_string(environment.get(key)):
                    errors.append(f"deploy.environments[{index}].{key} is required")
        if not deploy and get(data, "deploy.skipApproved") is not True:
            errors.append("deploy.skipApproved must be true when deployment is skipped")

    for key in ("maxConcurrentWorkItems", "maxAutofixAttempts", "supervisionPollMinutes"):
        value = get(data, f"guardrails.{key}", 3 if key != "supervisionPollMinutes" else 10)
        if not positive_int(value):
            errors.append(f"guardrails.{key} must be a positive integer")

    confirm = get(data, "guardrails.confirmEachRun", True)
    if not isinstance(confirm, bool):
        errors.append("guardrails.confirmEachRun must be a boolean")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate the autonomous delivery loop configuration."
    )
    parser.add_argument("project", nargs="?", default=".", help="project root")
    parser.add_argument(
        "--workflow",
        default="delivery-loop",
        help="workflow name under .claude/pipelines/",
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    args = parser.parse_args(argv)

    project = Path(args.project).resolve()
    path, conflicts = resolve(project, args.workflow)
    data, errors = load_config(path)
    if conflicts:
        data = None
        errors = ["conflicting configurations require review: " + ", ".join(map(str, conflicts))]
    warnings: list[str] = []
    if data is not None:
        defaults_file = defaults_path(path)
        if defaults_file.exists():
            defaults, default_errors = load_config(defaults_file)
            if default_errors:
                errors.extend(default_errors)
            else:
                data = merge_defaults(defaults, data)
        if not errors:
            errors, warnings = validate(data)
    else:
        legacy = legacy_configs(project, args.workflow)
        if legacy:
            warnings.append(
                "legacy configuration found; map it to the new schema and confirm with the user: "
                + ", ".join(str(item) for item in legacy)
            )

    result = {
        "ok": not errors,
        "config": str(path),
        "errors": errors,
        "warnings": warnings,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"config: {path}")
        if result["ok"]:
            print("ok: configuration is complete")
        for warning in warnings:
            print(f"warn: {warning}")
        for error in errors:
            print(f"error: {error}")
        if errors:
            print(
                "next: ask once for the missing values, write them to config, and re-run"
            )

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
