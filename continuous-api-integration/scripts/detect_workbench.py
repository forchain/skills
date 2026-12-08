#!/usr/bin/env python3
"""Resolve the current agent workbench: environment first, config fallback, Orca default."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def configured_workbench(project_root: str, workflow: str) -> str | None:
    path = Path(project_root).resolve() / "workflows" / workflow / "roles.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    value = data.get("workbench")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def detect(project_root: str, workflow: str) -> tuple[str, str]:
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
    parser.add_argument("--workflow", default="continuous-api-integration")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    workbench, source = detect(args.project_root, args.workflow)
    if args.json:
        print(json.dumps({"workbench": workbench, "source": source}))
    else:
        print(f"{workbench} ({source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
