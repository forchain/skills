#!/usr/bin/env python3
"""Synchronize installed loop skills from an explicitly trusted Git remote.

The caller supplies a session id, trusted remote, branch, installed revision and
optionally a host reload command. Without one, prepare returns a digest and
requires the agent to read the installed instructions before confirmation.
"""
import argparse
import ast
import contextlib
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

SKILLS = ('delivery-loop', 'improvement-loop')
LEGACY = {'delivery-loop': 'autonomous-delivery-loop', 'improvement-loop': 'workflow-generalizer'}


def git(*args, cwd=None):
    return subprocess.run(['git', *args], cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def digest(path):
    h = hashlib.sha256()
    for item in sorted(path.rglob('*')):
        if item.is_symlink():
            raise ValueError(f'symlink in skill: {item}')
        if item.is_file() and '__pycache__' not in item.parts and not item.name.endswith('.pyc'):
            h.update(str(item.relative_to(path)).encode() + b'\0')
            h.update(str(item.stat().st_mode & 0o111).encode() + b'\0')
            h.update(item.read_bytes())
            h.update(b'\0')
    return h.hexdigest()


def export(repo, revision, skill, dest):
    import tarfile
    import io
    names = (skill, LEGACY[skill])
    for name in names:
        if subprocess.run(['git', 'cat-file', '-e', f'{revision}:{name}/SKILL.md'], cwd=repo, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            archive = git('archive', revision, name, cwd=repo)
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                for member in tar.getmembers():
                    if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                        raise ValueError('unsafe archive member')
                tar.extractall(dest, filter='data')
            return Path(dest) / name
    raise ValueError(f'{skill} missing at {revision}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--remote', required=True, help='explicitly trusted remote')
    p.add_argument('--branch', required=True, help='trusted merged branch')
    p.add_argument('--revision', required=True, help='known installed commit')
    p.add_argument('--install-root', required=True)
    p.add_argument('--session', required=True)
    p.add_argument('--entry', required=True, choices=SKILLS)
    p.add_argument('--state-dir', required=True)
    p.add_argument('--loaded-digest', help='digest of the already loaded entry, if verified')
    p.add_argument('--confirm', help='digest of the entry the agent has read after prepare')
    p.add_argument('--abort', action='store_true', help='restore the previous installation after prepare')
    p.add_argument('--reload-command', nargs='+', help='host command, passed revision and installed paths')
    a = p.parse_args()
    if not re.fullmatch(r'[0-9a-fA-F]{40,64}', a.revision):
        raise ValueError('installed revision must be a full commit hash')
    root = Path(a.install_root).resolve()
    state = Path(a.state_dir).resolve()
    state.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256((a.session + '\0' + a.entry + '\0' + str(root) + '\0' + a.remote + '\0' + a.branch).encode()).hexdigest()
    with (state / 'lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        marker = state / (key + '.json')
        install_key = hashlib.sha256((str(root) + '\0' + a.remote + '\0' + a.branch).encode()).hexdigest()
        installed_record = state / ('installed-' + install_key + '.json')
        pending_file = state / ('pending-' + install_key + '.json')
        if pending_file.exists():
            pending = json.loads(pending_file.read_text())
            if pending['key'] != key:
                raise ValueError('another entry has an unconfirmed update')
            if a.abort:
                actual = {name: digest(Path(path)) for name, path in pending['paths'].items()}
                if actual != pending['record']['hashes']:
                    raise ValueError('installation changed after prepare; refusing to overwrite local work')
                for item in pending['backups'].values():
                    path, backup = Path(item['path']), Path(item['backup'])
                    if path.exists():
                        shutil.rmtree(path)
                    os.replace(backup, path)
                pending_file.unlink()
                print(json.dumps({'status': 'aborted'}))
                return
            if not a.confirm:
                print(json.dumps({'status': 'needs-confirmation', **pending['public']}))
                return 2
            actual = {name: digest(Path(path)) for name, path in pending['paths'].items()}
            if actual != pending['record']['hashes'] or a.confirm != actual[a.entry]:
                raise ValueError('confirmation digest does not match prepared installation')
            for file, value in ((marker, pending['record']), (installed_record, pending['record'])):
                temp = file.with_suffix('.tmp')
                temp.write_text(json.dumps(value))
                os.replace(temp, file)
            for item in pending['backups'].values():
                shutil.rmtree(item['backup'])
            pending_file.unlink()
            print(json.dumps({'status': 'confirmed', **pending['record']}))
            return
        if a.confirm or a.abort:
            raise ValueError('no prepared update to confirm or abort')
        installed = {}
        for skill in SKILLS:
            matches = [root / n for n in (skill, LEGACY[skill]) if (root / n).exists()]
            if len(matches) > 1:
                raise ValueError(f'conflicting installed copies: {skill}')
            if matches:
                if matches[0].is_symlink() or not matches[0].is_dir():
                    raise ValueError(f'unsupported install location: {matches[0]}')
                installed[skill] = matches[0]
        if a.entry not in installed:
            raise ValueError('invoked skill is not installed')
        if marker.exists():
            cached = json.loads(marker.read_text())
            if cached['hashes'] == {s: digest(path) for s, path in installed.items()}:
                print(json.dumps({'status': 'cached', **cached}))
                return
        with tempfile.TemporaryDirectory(prefix='loop-update-') as tmp:
            repo = Path(tmp) / 'source.git'
            git('clone', '--bare', '--single-branch', '--branch', a.branch, '--', a.remote, str(repo))
            revision = git('rev-parse', 'HEAD^{commit}', cwd=repo).decode().strip()
            baseline_arg = a.revision
            if installed_record.exists():
                prior = json.loads(installed_record.read_text())
                if prior['hashes'] == {s: digest(path) for s, path in installed.items()}:
                    baseline_arg = prior['revision']
            baseline = git('rev-parse', '--verify', baseline_arg + '^{commit}', cwd=repo).decode().strip()
            staging = Path(tmp) / 'stage'; staging.mkdir()
            previous = Path(tmp) / 'previous'; previous.mkdir()
            changed = {}
            for skill, path in installed.items():
                old = export(repo, baseline, skill, previous)
                if digest(old) != digest(path):
                    raise ValueError(f'local changes or incorrect baseline: {path}')
                new = export(repo, revision, skill, staging)
                if not (new / 'SKILL.md').is_file() or not (new / 'agents' / 'openai.yaml').is_file():
                    raise ValueError(f'invalid skill: {skill}')
                metadata = (new / 'SKILL.md').read_text(encoding='utf-8')
                if not metadata.startswith('---\n') or f'name: {skill}\n' not in metadata.split('---', 2)[1]:
                    raise ValueError(f'invalid skill metadata: {skill}')
                for script in new.rglob('*.py'):
                    ast.parse(script.read_text(encoding='utf-8'), filename=str(script))
                if digest(new) != digest(path):
                    changed[skill] = new
            backups = {}
            try:
                for skill, new in changed.items():
                    path = installed[skill]
                    backup = path.with_name(path.name + '.loop-update-backup')
                    if backup.exists():
                        raise ValueError(f'backup already exists: {backup}')
                    staged = path.with_name(path.name + '.loop-update-staged')
                    if staged.exists():
                        raise ValueError(f'staging already exists: {staged}')
                    shutil.copytree(new, staged)
                    os.replace(path, backup)
                    backups[skill] = backup
                    if digest(backup) != digest(previous / (skill if (previous / skill).exists() else LEGACY[skill])):
                        raise ValueError(f'local changes during update: {path}')
                    os.replace(staged, path)
                if a.reload_command:
                    result = subprocess.run(a.reload_command + [revision] + [str(x) for x in installed.values()], capture_output=True, text=True, check=True)
                    if result.stdout.strip() != 'LOADED ' + revision:
                        raise ValueError('host did not attest to loading the requested revision')
                for skill, new in changed.items():
                    if digest(installed[skill]) != digest(new):
                        raise ValueError(f'installed skill changed during reload: {skill}')
                record = {'source': a.remote, 'branch': a.branch, 'revision': revision, 'hashes': {s: digest(path) for s, path in installed.items()}}
                if not a.reload_command and (changed or a.loaded_digest != record['hashes'][a.entry]):
                    public = {'source': a.remote, 'branch': a.branch, 'revision': revision,
                              'entry_path': str(installed[a.entry]), 'entry_digest': record['hashes'][a.entry]}
                    pending = {'key': key, 'record': record, 'public': public,
                               'paths': {name: str(path) for name, path in installed.items()},
                               'backups': {name: {'path': str(installed[name]), 'backup': str(path)} for name, path in backups.items()}}
                    temp = pending_file.with_suffix('.tmp')
                    temp.write_text(json.dumps(pending))
                    os.replace(temp, pending_file)
                    print(json.dumps({'status': 'needs-confirmation', **public}))
                    return 2
                for file in (marker, installed_record):
                    temp = file.with_suffix('.tmp')
                    temp.write_text(json.dumps(record))
                    os.replace(temp, file)
            except BaseException:
                marker.unlink(missing_ok=True)
                for path in installed.values():
                    staged = path.with_name(path.name + '.loop-update-staged')
                    if staged.exists():
                        shutil.rmtree(staged)
                for skill, backup in backups.items():
                    path = installed[skill]
                    if path.exists():
                        shutil.rmtree(path)
                    os.replace(backup, path)
                raise
            for backup in backups.values():
                shutil.rmtree(backup)
            print(json.dumps({'status': 'updated' if changed else 'unchanged', **record}))


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError) as exc:
        print(f'update blocked: {exc}', file=__import__('sys').stderr)
        raise SystemExit(1)
