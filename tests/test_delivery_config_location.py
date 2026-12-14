import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'delivery-loop' / 'scripts'


def run(script, project):
    env = {k: v for k, v in os.environ.items() if not k.startswith('ORCA_') and k not in ('HERDR_ENV', 'TERM_PROGRAM')}
    return subprocess.run([sys.executable, str(SCRIPTS / script), str(project), '--json'], capture_output=True, text=True, env=env)


def test_existing_configuration_and_conflict(tmp_path):
    old = tmp_path / '.claude/pipelines/autonomous-delivery-loop/config.json'
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps({'workbench': 'herdr'}))
    checked = run('check_config.py', tmp_path)
    assert json.loads(checked.stdout)['config'] == str(old)
    detected = run('detect_workbench.py', tmp_path)
    assert json.loads(detected.stdout)['workbench'] == 'herdr'
    current = tmp_path / '.claude/pipelines/delivery-loop/config.json'
    current.parent.mkdir(parents=True)
    current.write_text('{}')
    assert 'conflicting configurations' in run('check_config.py', tmp_path).stdout
    assert run('detect_workbench.py', tmp_path).returncode != 0
    assert old.read_text() == json.dumps({'workbench': 'herdr'})


def test_minimal_configuration_and_explicit_deployment_skip(tmp_path):
    config = tmp_path / '.claude/pipelines/delivery-loop/config.json'
    config.parent.mkdir(parents=True)
    data = {'branches': {'target': 'main'}, 'sources': [{'type': 'assigned-issues'}],
            'testing': {'pageRegression': False, 'portRange': [23000, 23001], 'commands': {'static': 'check', 'regression': 'test'}},
            'deploy': {'environments': [], 'skipApproved': True}}
    config.write_text(json.dumps(data))
    result = run('check_config.py', tmp_path)
    assert result.returncode == 0, result.stdout
    data['deploy']['skipApproved'] = False
    config.write_text(json.dumps(data))
    result = run('check_config.py', tmp_path)
    assert result.returncode != 0
    assert 'deploy.skipApproved' in result.stdout
    del data['testing']['commands']['static']
    config.write_text(json.dumps(data))
    assert 'testing.commands.static' in run('check_config.py', tmp_path).stdout
