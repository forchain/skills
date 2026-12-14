import json
import re
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'delivery-loop/scripts/supervision.py'


def check(**data):
    result = subprocess.run([sys.executable, str(SCRIPT)], text=True,
                            input=json.dumps(data), capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr)
    return json.loads(result.stdout)


@pytest.mark.parametrize('events', [
    ['comments/a', 'comments/b'],
    ['branch/one@abc', 'branch/one@def'],
])
def test_missed_ticks_partial_scan_and_replay(events):
    args = dict(check='patrol', authorized=True, covered=10, due=40, interval=10, seen=[])
    # Two missed ticks, then a partial page. Only durable records count as seen.
    partial = check(**args, discovered=events[:1], complete=False)
    assert partial == {'covered': 10, 'record': events[:1], 'overdue': True}
    args['seen'].extend(partial['record'])
    replay = check(**args, discovered=events + events, complete=True)
    assert replay == {'covered': 40, 'record': events[1:], 'overdue': True}
    args.update(covered=40, seen=events)
    assert check(**args, discovered=events, complete=True) == {
        'covered': 40, 'record': [], 'overdue': False}
    with pytest.raises(ValueError):
        check(**dict(args, due=20), discovered=[], complete=True)


def test_receipt_is_specific_to_message_and_recipient():
    args = dict(check='receipt', authorized=True, target='owner', message='event-1',
                attempts=1, limit=2, observed_message='event-1')
    assert check(**args, observed_target='sender') == 'wrong_destination'
    assert check(**args, observed_target='owner') == 'delivered'
    args.update(observed_message='old')
    assert check(**args, observed_target='owner') == 'recheck'
    args.update(attempts=2)
    assert check(**args, observed_target=None) == 'unconfirmed'


def test_release_block_does_not_block_independent_validation():
    args = dict(check='stage', authorized=True, writer='new', actor='new', head='v2', evidence_head='v2',
                generation=2, held_generation=2, exclusive=True, passed=['sandbox'])
    assert check(**args, required=['sandbox']) == 'ready'
    assert check(**args, required=['sandbox', 'release']) == 'blocked'
    assert check(**dict(args, evidence_head='v1'), required=['sandbox']) == 'blocked'
    args.update(required=[])
    for change in [dict(actor='old'), dict(held_generation=1), dict(exclusive=False),
                   dict(exclusive='false'), dict(writer=None)]:
        assert check(**dict(args, **change)) == 'read_only'


@pytest.mark.parametrize('kind', ['patrol', 'receipt', 'stage'])
def test_revocation_stops_recovery(kind):
    assert check(check=kind, authorized=False) == 'stop'


def test_runbook_examples():
    doc = SCRIPT.parents[1] / 'references/supervision.md'
    examples = re.findall(r'```json\n(.*?)\n```', doc.read_text(), re.S)
    assert [check(**json.loads(row)) for row in examples] == [
        {'covered': 40, 'record': ['b'], 'overdue': True}, 'wrong_destination', 'ready']


def test_unknown_recipient_and_incomplete_input():
    with pytest.raises(ValueError):
        check(check='receipt', authorized=True, target='', message='m',
              observed_target='', observed_message='m', attempts=1, limit=2)
    with pytest.raises(ValueError):
        check(check='stage', authorized=True, required=[])
