"""Task-local intent discovery; port of Kotlin Intent. See docs/INTENT-DISCOVERY.md."""
from __future__ import annotations

import math
from typing import Sequence


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(row, n):
    values = row.split('\t')
    _require(len(values) == n and '\r' not in row and '\n' not in row, f'Invalid intent row: {row}')
    return values


def _token(s):
    _require(bool(s) and all(c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-' for c in s), f'Invalid intent identifier: {s}')
    return s


def _sorted_map(entries):
    out = {}
    for k, v in entries:
        _require(k not in out, 'Duplicate intent identifier')
        out[k] = v
    return dict(sorted(out.items()))


def _entropy(p):
    return 0.0 if p <= 0 or p >= 1 else -(p * math.log(p) + (1 - p) * math.log(1 - p)) / math.log(2)


def _information(low, high):
    """Expected binary information in millionths of a bit; 3:1 response likelihood assumption."""
    odds = (low - high) * math.log(3)
    p = 1 / (1 + math.exp(-odds)) if odds >= 0 else math.exp(odds) / (1 + math.exp(odds))
    return math.floor(max(0.0, _entropy(.25 + .5 * p) - _entropy(.25)) * 1_000_000 + .5)


def plan_intent(axes: Sequence[str], options: Sequence[str], comparisons: Sequence[str], events: Sequence[str]) -> list[str]:
    """Replay immutable caller-owned rows; return state, axes, evidence, outcomes and ranked contrasts.

    Only verified single-axis comparisons with known backgrounds count toward a directional
    preference. Explicit requirements and acceptance remain separate from inferred evidence.
    """
    def axis_row(row):
        axis, raw = _fields(row, 2)
        values = [_token(v) for v in raw.split('|')]
        _require(len(values) >= 2 and len(values) == len(set(values)), f'Invalid axis: {axis}')
        return _token(axis), set(values)

    dimensions = _sorted_map(axis_row(row) for row in axes)
    _require(bool(dimensions), 'No intent axes')

    def option_row(row):
        option, raw = _fields(row, 2)
        pairs = []
        for entry in raw.split('|') if raw else []:
            f = entry.split('=')
            _require(len(f) == 2 and f[1] in dimensions.get(f[0], set()), f'Invalid option value: {entry}')
            pairs.append(tuple(f))
        return _token(option), _sorted_map(pairs)

    alternatives = _sorted_map(option_row(row) for row in options)

    def background(values, axis):
        return '|'.join(f'{k}={v}' for k, v in sorted(values.items()) if k != axis)

    seen_pairs = set()

    def comparison_row(row):
        cid, left, right, verified = _fields(row, 4)
        _require(left in alternatives and right in alternatives, f'Unknown option: {left if left not in alternatives else right}')
        a, b = alternatives[left], alternatives[right]
        pair = tuple(sorted((left, right)))
        _require(left != right and pair not in seen_pairs, f'Duplicate comparison: {cid}')
        seen_pairs.add(pair)
        _require(verified in ('yes', 'no'), f'Invalid verification: {cid}')
        changed = [axis for axis in dimensions if a.get(axis) != b.get(axis)]
        key = None
        if verified == 'yes' and len(changed) == 1 and a.keys() == dimensions.keys() == b.keys():
            axis = changed[0]
            low, high = sorted((a[axis], b[axis]))
            key = (axis, low, high, background(a, axis))
        return _token(cid), (left, right, key)

    contrasts = _sorted_map(comparison_row(row) for row in comparisons)
    required, delegated = {}, set()
    epochs = dict.fromkeys(dimensions, 0)
    shown, event_ids = {}, set()
    baseline, requested = None, True

    def feasible(option):
        return all(alternatives[option].get(k) == v for k, v in required.items())

    def eligible(contrast):
        left, right, key = contrast
        if key is None:
            return False
        axis, _, _, context = key
        if axis in required or axis in delegated or not feasible(left) or not feasible(right):
            return False
        if baseline is None:
            return True
        base = alternatives[baseline]
        return base.keys() >= dimensions.keys() - {axis} and background(base, axis) == context

    for row in events:
        event, kind, target, value = _fields(row, 4)
        _require(_token(event) not in event_ids, f'Duplicate intent event: {event}')
        event_ids.add(event)
        if kind in ('REQUIRE', 'DELEGATE', 'REOPEN'):
            _require(target in dimensions, f'Unknown axis: {target}')
            if kind == 'REQUIRE':
                _require(value in dimensions[target], f'Invalid required value: {target}')
                changed = required.get(target) != value or target in delegated
            else:
                _require(not value, f'Unexpected value: {event}')
                changed = kind == 'REOPEN' or target not in delegated
            if changed:
                epochs[target] += 1
                requested = True
            required.pop(target, None)
            delegated.discard(target)
            if kind == 'REQUIRE':
                required[target] = value
            if kind == 'DELEGATE':
                delegated.add(target)
        elif kind in ('BASELINE', 'ACCEPT'):
            _require(not value and target in alternatives, f'Invalid baseline: {event}')
            _require(kind != 'BASELINE' or baseline is None, 'Baseline already set; use ACCEPT')
            _require(kind != 'ACCEPT' or feasible(target), f'Acceptance violates a requirement: {target}')
            baseline, requested = target, False
        elif kind in ('DISSATISFIED', 'EXPLORE'):
            _require(not value and target == (baseline or ''), f'Feedback must name current baseline: {event}')
            requested = True
        elif kind == 'SHOW':
            _require(target in contrasts, f'Unknown comparison: {target}')
            _require(not value and target not in shown, f'Comparison already shown or invalid: {event}')
            key = contrasts[target][2] if eligible(contrasts[target]) else None
            shown[target] = [key, epochs[key[0]] if key else -1, 'PENDING']
        elif kind == 'VOTE':
            _require(target in shown, f'Comparison not shown: {target}')
            _require(value in ('A', 'B', 'TIE', 'NEITHER', 'UNSURE', 'WITHDRAW'), f'Invalid vote: {event}')
            shown[target][2] = value
        else:
            raise ValueError(f'Unknown intent event: {kind}')

    evidence = {}
    for cid, (key, epoch, vote) in shown.items():
        if key is None or epoch != epochs[key[0]] or vote not in ('A', 'B'):
            continue
        winner = contrasts[cid][0 if vote == 'A' else 1]
        count = evidence.setdefault(key, [0, 0])
        count[0 if alternatives[winner][key[0]] == key[1] else 1] += 1
    questions = []
    for cid, contrast in contrasts.items():
        if cid not in shown and eligible(contrast):
            key = contrast[2]
            low, high = evidence.get(key, (0, 0))
            questions.append((-_information(low, high), low + high, cid, key[0]))
    questions.sort()
    mismatches = sorted(k for k, v in required.items() if baseline is None or alternatives[baseline].get(k) != v)
    action = ('REFINE' if mismatches else 'HOLD' if not requested else 'EXPLORE' if questions else
              'DELEGATE' if delegated else 'ASK')
    out = [('STATE', baseline or '', 'open' if requested else 'closed', action, '|'.join(mismatches))]
    for axis in dimensions:
        status = 'REQUIRED' if axis in required else 'DELEGATED' if axis in delegated else 'UNKNOWN'
        out.append(('AXIS', axis, status, required.get(axis, ''), str(epochs[axis])))
    for key, (low, high) in sorted(evidence.items()):
        out.append(('EVIDENCE', *key, str(low), str(high)))
    for cid, (key, epoch, vote) in sorted(shown.items()):
        out.append(('OUTCOME', cid, vote, 'UNATTRIBUTED' if key is None else 'HISTORICAL' if epoch != epochs[key[0]] else 'CURRENT'))
    if action == 'EXPLORE':
        for score, count, cid, axis in questions:
            out.append(('NEXT', cid, axis, str(-score), str(count)))
    return ['\t'.join(row) for row in out]
