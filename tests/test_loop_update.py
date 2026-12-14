import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
UPDATER = ROOT / 'delivery-loop/scripts/update_skills.py'


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, message):
    git(repo, 'add', '.')
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', message)
    return git(repo, 'rev-parse', 'HEAD')


def test_update_cache_reload_failure_and_retry(tmp_path):
    repo = tmp_path / 'source'; repo.mkdir()
    git(repo, 'init', '-b', 'main')
    for name in ('delivery-loop', 'improvement-loop'):
        skill = repo / name
        (skill / 'agents').mkdir(parents=True)
        (skill / 'SKILL.md').write_text(f'---\nname: {name}\n---\nold')
        (skill / 'agents/openai.yaml').write_text('old')
    old = commit(repo, 'old')
    install = tmp_path / 'installed'; install.mkdir()
    for name in ('delivery-loop', 'improvement-loop'):
        shutil.copytree(repo / name, install / name)
    (repo / 'delivery-loop/SKILL.md').write_text('---\nname: delivery-loop\n---\nnew')
    new = commit(repo, 'new')
    reload = tmp_path / 'reload.py'
    reload.write_text('import sys\nprint("LOADED " + sys.argv[1])\n')
    cmd = [sys.executable, str(UPDATER), '--remote', str(repo), '--branch', 'main', '--revision', old, '--install-root', str(install), '--state-dir', str(tmp_path / 'state'), '--session', 'one', '--entry', 'delivery-loop', '--reload-command', sys.executable, str(reload)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['revision'] == new
    assert (install / 'delivery-loop/SKILL.md').read_text() == '---\nname: delivery-loop\n---\nnew'
    assert json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)['status'] == 'cached'
    (repo / 'improvement-loop/SKILL.md').write_text('---\nname: improvement-loop\n---\nnewer')
    latest = commit(repo, 'later')
    cmd[cmd.index('delivery-loop', cmd.index('--entry'))] = 'improvement-loop'
    reload.write_text('print("stale")\n')
    failed = subprocess.run(cmd, capture_output=True, text=True)
    assert failed.returncode != 0
    assert (install / 'improvement-loop/SKILL.md').read_text() == '---\nname: improvement-loop\n---\nold'
    reload.write_text('import sys\nprint("LOADED " + sys.argv[1])\n')
    retried = subprocess.run(cmd, capture_output=True, text=True, check=True)
    assert json.loads(retried.stdout)['revision'] == latest
    assert (install / 'improvement-loop/SKILL.md').read_text() == '---\nname: improvement-loop\n---\nnewer'
    (install / 'delivery-loop/SKILL.md').write_text('local edit')
    cmd[cmd.index('one')] = 'two'
    assert subprocess.run(cmd, capture_output=True, text=True).returncode != 0
    assert (install / 'delivery-loop/SKILL.md').read_text() == 'local edit'


def test_agent_prepare_confirm_and_abort(tmp_path):
    source = tmp_path / 'source'; source.mkdir()
    git(source, 'init', '-b', 'main')
    skill = source / 'improvement-loop'
    (skill / 'agents').mkdir(parents=True)
    (skill / 'SKILL.md').write_text('---\nname: improvement-loop\n---\noriginal')
    (skill / 'agents/openai.yaml').write_text('original')
    old = commit(source, 'old')
    install = tmp_path / 'install'; install.mkdir()
    shutil.copytree(skill, install / 'improvement-loop')
    (skill / 'SKILL.md').write_text('---\nname: improvement-loop\n---\nnew')
    commit(source, 'new')
    state = tmp_path / 'state'
    cmd = [sys.executable, str(UPDATER), '--remote', str(source), '--branch', 'main', '--revision', old,
           '--install-root', str(install), '--state-dir', str(state), '--session', 'manual', '--entry', 'improvement-loop']
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 2
    prepared = json.loads(result.stdout)
    assert prepared['status'] == 'needs-confirmation'
    assert (Path(prepared['entry_path']) / 'SKILL.md').read_text().endswith('new')
    assert subprocess.run(cmd + ['--confirm', 'wrong'], capture_output=True).returncode != 0
    assert subprocess.run(cmd + ['--abort'], capture_output=True).returncode == 0
    assert (install / 'improvement-loop/SKILL.md').read_text().endswith('original')
    prepared = json.loads(subprocess.run(cmd, capture_output=True, text=True).stdout)
    result = subprocess.run(cmd + ['--confirm', prepared['entry_digest']], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['status'] == 'confirmed'
    assert json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)['status'] == 'cached'


def test_abort_preserves_changes_after_prepare(tmp_path):
    source = tmp_path / 'source'; source.mkdir(); git(source, 'init', '-b', 'main')
    skill = source / 'delivery-loop'; (skill / 'agents').mkdir(parents=True)
    (skill / 'SKILL.md').write_text('---\nname: delivery-loop\n---\nold')
    (skill / 'agents/openai.yaml').write_text('old')
    old = commit(source, 'old')
    install = tmp_path / 'install'; install.mkdir(); shutil.copytree(skill, install / 'delivery-loop')
    (skill / 'SKILL.md').write_text('---\nname: delivery-loop\n---\nnew'); commit(source, 'new')
    cmd = [sys.executable, str(UPDATER), '--remote', str(source), '--branch', 'main', '--revision', old,
           '--install-root', str(install), '--state-dir', str(tmp_path / 'state'), '--session', 's', '--entry', 'delivery-loop']
    assert subprocess.run(cmd, capture_output=True).returncode == 2
    path = install / 'delivery-loop/SKILL.md'; path.write_text('local work')
    result = subprocess.run(cmd + ['--abort'], capture_output=True, text=True)
    assert result.returncode != 0
    assert path.read_text() == 'local work'


def test_unchanged_loaded_entry_needs_no_confirmation(tmp_path):
    import hashlib
    source = tmp_path / 'source'; source.mkdir(); git(source, 'init', '-b', 'main')
    skill = source / 'delivery-loop'; (skill / 'agents').mkdir(parents=True)
    (skill / 'SKILL.md').write_text('---\nname: delivery-loop\n---\ncurrent')
    (skill / 'agents/openai.yaml').write_text('current')
    revision = commit(source, 'current')
    install = tmp_path / 'install'; install.mkdir(); shutil.copytree(skill, install / 'delivery-loop')
    loaded = install / 'delivery-loop'
    h = hashlib.sha256()
    for path in sorted(loaded.rglob('*')):
        if path.is_file():
            h.update(str(path.relative_to(loaded)).encode() + b'\0')
            h.update(str(path.stat().st_mode & 0o111).encode() + b'\0')
            h.update(path.read_bytes() + b'\0')
    cmd = [sys.executable, str(UPDATER), '--remote', str(source), '--branch', 'main', '--revision', revision,
           '--install-root', str(install), '--state-dir', str(tmp_path / 'state'), '--session', 's', '--entry', 'delivery-loop', '--loaded-digest', h.hexdigest()]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['status'] == 'unchanged'
