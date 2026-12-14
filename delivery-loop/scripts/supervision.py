"""Evaluate one supervisor observation from stdin. No I/O to hosts or worktrees."""
import json
import sys


def identity(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('expected nonempty identifier')
    return value


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError('expected nonnegative integer')
    return value


def patrol(covered, due, interval, seen, discovered, complete):
    """One source, inclusive lower bound. Tokens include the source version."""
    if not count(interval):
        raise ValueError("expected positive interval")
    if count(due) < count(covered):
        raise ValueError('coverage cannot move backwards')
    if not isinstance(seen, list) or not isinstance(discovered, list):
        raise ValueError('expected lists of stable event identifiers')
    known = set(map(identity, seen))
    new = [key for key in dict.fromkeys(map(identity, discovered)) if key not in known]
    return {'covered': due if complete is True else covered, 'record': new,
            'overdue': due - covered > interval}


def receipt(target, message, observed_target, observed_message, attempts, limit):
    count(attempts)
    count(limit)
    if identity(target) == observed_target and identity(message) == observed_message:
        return 'delivered'
    if observed_target is not None and observed_target != target:
        return 'wrong_destination'
    return 'recheck' if attempts < limit else 'unconfirmed'


def stage(required, passed, head, evidence_head, writer, actor, generation, held_generation, exclusive):
    """Only evaluate prerequisites for this stage on the current revision."""
    if not isinstance(required, list) or not isinstance(passed, list):
        raise ValueError('expected lists of gate identifiers')
    if (exclusive is not True or identity(actor) != writer
            or count(generation) != count(held_generation)):
        return 'read_only'
    missing = set(map(identity, required))
    if identity(head) == evidence_head:
        missing.difference_update(map(identity, passed))
    return 'blocked' if missing else 'ready'


def evaluate(check, authorized, **data):
    if authorized is not True:
        return 'stop'
    return {'patrol': patrol, 'receipt': receipt, 'stage': stage}[check](**data)


if __name__ == '__main__':
    try:
        print(json.dumps(evaluate(**json.load(sys.stdin)), ensure_ascii=False))
    except (ValueError, TypeError, KeyError):
        sys.exit('Invalid supervision input; do not advance or write')
