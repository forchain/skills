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
