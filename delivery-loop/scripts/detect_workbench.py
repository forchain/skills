#!/usr/bin/env python3
"""Resolve the current agent workbench: environment first, config fallback, Orca default."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from config_location import defaults_path, merge_defaults, resolve


def configured_workbench(project_root: str, workflow: str) -> str | None:
    selected, conflicts = resolve(Path(project_root).resolve(), workflow)
    if conflicts:
        raise ValueError("conflicting configurations require review: " + ", ".join(map(str, conflicts)))
    try:
        data = json.loads(selected.read_text(encoding="utf-8"))
        defaults_file = defaults_path(selected)
        if defaults_file.exists():
            defaults = json.loads(defaults_file.read_text(encoding="utf-8"))
            if not isinstance(defaults, dict):
                raise ValueError(f"invalid defaults: {defaults_file}")
            data = merge_defaults(defaults, data)
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"invalid configuration: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"invalid configuration: {selected}")
    value = data.get("workbench")
    return value.strip() if isinstance(value, str) and value.strip() else None



def detect(project_root: str, workflow: str) -> tuple[str, str]:
    _, conflicts = resolve(Path(project_root).resolve(), workflow)
    if conflicts:
        raise ValueError("conflicting configurations require review: " + ", ".join(map(str, conflicts)))
    if os.environ.get("HERDR_ENV") == "1":
        return "herdr", "env:HERDR_ENV=1"
    if os.environ.get("TERM_PROGRAM") == "Orca" or any(
        key.startswith("ORCA_") for key in os.environ
    ):
        return "orca", "env:ORCA_*"
    configured = configured_workbench(project_root, workflow)
    if configured:
        return configured, "config"
    return "orca", "default"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resolve the current agent workbench.")
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--workflow", default="delivery-loop")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        workbench, source = detect(args.project_root, args.workflow)
    except ValueError as exc:
        print(f"error: {exc}")
        return 1
    if args.json:
        print(json.dumps({"workbench": workbench, "source": source}))
    else:
        print(f"{workbench} ({source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
