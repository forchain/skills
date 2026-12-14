"""Resolve the existing delivery configuration without moving state."""
from pathlib import Path


def resolve(project: Path, workflow: str) -> tuple[Path, list[Path]]:
    base = project / '.claude' / 'pipelines'
    requested = base / workflow / 'config.json'
    if workflow != 'delivery-loop':
        return requested, []
    previous = base / 'autonomous-delivery-loop' / 'config.json'
    existing = [path for path in (requested, previous) if path.is_file()]
    if len(existing) > 1:
        return requested, existing
    return (existing[0] if existing else requested), []


def merge_defaults(defaults: dict, project: dict) -> dict:
    result = dict(defaults)
    for key, value in project.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_defaults(result[key], value)
        else:
            result[key] = value
    return result


def defaults_path(selected: Path) -> Path:
    return Path.home() / '.claude' / 'pipelines' / selected.parent.name / 'defaults.json'
