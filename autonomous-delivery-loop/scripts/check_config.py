#!/usr/bin/env python3
"""Validate the autonomous delivery loop's project configuration.

Usage:
    python3 check_config.py [project-root] [--json]

Exit 0 when the configuration is complete and usable; 1 otherwise. The script
checks shape only. It does not run the configured commands or verify access.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CONFIG_REL = Path(".claude/pipelines/delivery-loop/config.json")


def load_config(project: Path) -> tuple[dict | None, Path, list[str]]:
    path = project / CONFIG_REL
    if not path.exists():
        return None, path, [f"missing config: {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report the parse failure verbatim
        return None, path, [f"invalid JSON in {path}: {exc}"]
    if not isinstance(data, dict):
        return None, path, [f"{path}: top-level value must be an object"]
    return data, path, []


def get(data: dict, dotted: str, default=None):
    current = data
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def non_empty_string(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate(data: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not non_empty_string(get(data, "branches.target")):
        errors.append("branches.target is required")

    assigned = get(data, "triggers.assignedIssues", True)
    feedback = get(data, "triggers.feedbackIssue")
    if not assigned and feedback in (None, "", 0):
        errors.append(
            "at least one trigger source is required: "
            "triggers.assignedIssues=true or triggers.feedbackIssue=<number>"
        )
    if feedback is not None and (
        not isinstance(feedback, int) or isinstance(feedback, bool) or feedback < 1
    ):
        errors.append("triggers.feedbackIssue must be a positive issue number or null")

    interval = get(data, "triggers.patrolIntervalMinutes", 10)
    if not isinstance(interval, int) or isinstance(interval, bool) or interval < 1:
        errors.append("triggers.patrolIntervalMinutes must be a positive integer")

    fixer = get(data, "roles.fixer", {})
    if not isinstance(fixer, dict):
        errors.append("roles.fixer must be an object")
    else:
        engine = fixer.get("engine", "auto")
        if engine not in {"auto", "orca", "claude", "inline"}:
            errors.append("roles.fixer.engine must be auto, orca, claude, or inline")
        if engine != "inline":
            if not non_empty_string(fixer.get("harness")):
                errors.append("roles.fixer.harness is required unless engine is inline")
            if not non_empty_string(fixer.get("effort")):
                errors.append("roles.fixer.effort is required unless engine is inline")

    if get(data, "testing.database", "real") != "real":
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
    if not non_empty_string(get(data, "testing.browser")):
        errors.append("testing.browser is required")
    if not non_empty_string(get(data, "testing.regressionDir")):
        errors.append("testing.regressionDir is required")

    deploy = get(data, "deploy.environments")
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
        if not deploy:
            warnings.append(
                "deploy.environments is empty; the review plan must record explicit approval to skip deployment"
            )

    for key in ("maxConcurrentWorkItems", "maxAutofixAttempts"):
        value = get(data, f"guardrails.{key}", 3)
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            errors.append(f"guardrails.{key} must be a positive integer")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate the autonomous delivery loop configuration."
    )
    parser.add_argument("project", nargs="?", default=".", help="project root")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    args = parser.parse_args(argv)

    project = Path(args.project).resolve()
    data, path, errors = load_config(project)
    warnings: list[str] = []
    if data is not None:
        errors, warnings = validate(data)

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
