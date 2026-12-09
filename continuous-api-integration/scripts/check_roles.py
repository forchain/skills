#!/usr/bin/env python3
"""Validate workflows/<name>/roles.json before starting the integration workflow."""
from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

REQUIRED_ROLES = ("orchestrator", "inspector", "developer", "tester_pr", "devops")
REQUIRED_ROLE_FIELDS = ("harness", "model", "effort")


def is_text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def load_config(path: Path) -> tuple[dict | None, list[str]]:
    if not path.is_file():
        return None, [f"missing: {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [f"invalid JSON in {path}: {exc}"]
    if not isinstance(data, dict):
        return None, [f"invalid config in {path}: top level must be an object"]
    return data, []


def validate(data: dict) -> list[str]:
    missing: list[str] = []

    workbench = data.get("workbench")
    if workbench is not None and not is_text(workbench):
        missing.append("workbench (must be text or omitted)")

    pipeline = data.get("pipeline")
    if pipeline is not None:
        if not isinstance(pipeline, dict):
            missing.append("pipeline (object)")
        else:
            mode = pipeline.get("apiIntegration")
            if mode is not None and mode not in ("required", "skip"):
                missing.append(
                    'pipeline.apiIntegration (must be "required" or "skip")'
                )

    branches = data.get("branches")
    if not isinstance(branches, dict):
        missing.append("branches (object with source and target)")
    else:
        for key in ("source", "target"):
            if not is_text(branches.get(key)):
                missing.append(f"branches.{key}")

    roles = data.get("roles")
    if not isinstance(roles, dict):
        missing.append("roles (object)")
        return missing

    for name in REQUIRED_ROLES:
        role = roles.get(name)
        if not isinstance(role, dict):
            missing.append(f"roles.{name} (missing role)")
            continue
        for field in REQUIRED_ROLE_FIELDS:
            if not is_text(role.get(field)):
                missing.append(f"roles.{name}.{field}")
        host = role.get("host")
        if host is not None and not is_text(host):
            missing.append(f"roles.{name}.host (must be text or omitted for local)")
        skills = role.get("skills")
        if skills is not None and not (
            isinstance(skills, list) and all(is_text(skill) for skill in skills)
        ):
            missing.append(f"roles.{name}.skills (must be a list of strings)")

    for name in roles:
        if name in REQUIRED_ROLES:
            continue
        suggestion = difflib.get_close_matches(name, REQUIRED_ROLES, n=1, cutoff=0.5)
        detail = (
            f'unknown role; did you mean "{suggestion[0]}"?'
            if suggestion
            else "unknown role"
        )
        missing.append(
            f"roles.{name} ({detail} Canonical roles: {', '.join(REQUIRED_ROLES)})"
        )

    return missing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate a project's workflows/<name>/roles.json."
    )
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--workflow", default="continuous-api-integration")
    args = parser.parse_args(argv)

    path = Path(args.project_root).resolve() / "workflows" / args.workflow / "roles.json"
    data, errors = load_config(path)
    if data is not None:
        errors.extend(validate(data))

    if errors:
        print(f"roles.json is not ready: {path}", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        print(
            "Required: branches.source, branches.target; "
            "roles.{orchestrator,inspector,developer,tester_pr,devops}.{harness,model,effort}; "
            "host defaults to local.",
            file=sys.stderr,
        )
        print(
            "Ask once for every missing value above, then re-run this check.",
            file=sys.stderr,
        )
        return 1

    print(f"roles.json is complete: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
