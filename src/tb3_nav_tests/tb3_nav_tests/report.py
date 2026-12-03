"""Report helpers: classify results, write CSV, build Markdown (pure Python, no ROS)."""
import csv
from collections import Counter

from tb3_nav_tests.metrics import fmt

CSV_FIELDS = [
    'round', 'case', 'goal_x', 'goal_y', 'expect_success', 'outcome',
    'error_code', 'error_name', 'category', 'passed',
    'nav_time_s', 'path_len_m', 'recoveries', 'final_err_m', 'wall_sec',
]

LEGEND = [
    ('PASS', 'result matches expectation'),
    ('BT_ABORT', 'ABORTED with error_code 0: behavior-tree level failure '
                 '(e.g. controller did not acknowledge follow_path in time)'),
    ('PLANNER_ERROR', 'ABORTED with a non-zero error code that was not expected'),
    ('WRONG_ERROR_CODE', 'expected failure happened, but with a different error code'),
    ('SUCCEEDED_BUT_FAR', 'Nav2 reported success but TF shows the robot far from the goal'),
    ('UNEXPECTED_SUCCESS', 'goal expected to fail but succeeded'),
    ('TEST_TIMEOUT', 'test program timeout (no accept or no result in time)'),
    ('REJECTED', 'goal rejected (navigation nodes not active?)'),
]


def classify(outcome, code, expect_ok, passed):
    """Turn one case result into a failure category."""
    if passed:
        return 'PASS'
    if outcome == 'SUCCEEDED':
        return 'UNEXPECTED_SUCCESS' if not expect_ok else 'SUCCEEDED_BUT_FAR'
    if outcome in ('TIMEOUT', 'ACCEPT_TIMEOUT'):
        return 'TEST_TIMEOUT'
    if outcome == 'REJECTED':
        return 'REJECTED'
    if outcome == 'ABORTED':
        if code == 0:
            return 'BT_ABORT'
        return 'WRONG_ERROR_CODE' if not expect_ok else 'PLANNER_ERROR'
    return 'OTHER'


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def _blank(value):
    return '' if value is None else value


def write_csv(rows, path):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow({
                'round': r['round'], 'case': r['name'],
                'goal_x': r['x'], 'goal_y': r['y'],
                'expect_success': r['expect_ok'], 'outcome': r['outcome'],
                'error_code': r['code'], 'error_name': r['code_name'],
                'category': r['category'], 'passed': r['passed'],
                'nav_time_s': _blank(r['nav_time']),
                'path_len_m': _blank(r['path_len']),
                'recoveries': r['recoveries'],
                'final_err_m': _blank(r['final_err']),
                'wall_sec': round(r['wall_sec'], 2),
            })


def build_markdown(rows, tag, repeat, started, setup_error=None):
    lines = [
        f'# Nav2 regression report ({tag})', '',
        f'- time: {started}',
        f'- rounds: {repeat}',
        '- environment setup: '
        + ('OK' if setup_error is None else f'FAILED ({setup_error})'),
    ]
    if setup_error is not None or not rows:
        lines += ['', 'No navigation case was executed.']
        return '\n'.join(lines) + '\n'

    total = len(rows)
    passed = sum(1 for r in rows if r['passed'])
    lines += [f'- overall: {passed}/{total} passed ({100.0 * passed / total:.0f}%)', '']

    lines += ['## Per case', '',
              '| case | expected | runs | passed | pass rate | mean nav time (s) '
              '| mean path (m) | max recoveries |',
              '|---|---|---|---|---|---|---|---|']
    cases = list(dict.fromkeys(r['name'] for r in rows))
    for name in cases:
        rs = [r for r in rows if r['name'] == name]
        ok = [r for r in rs if r['outcome'] == 'SUCCEEDED']
        n_pass = sum(1 for r in rs if r['passed'])
        expected = 'success' if rs[0]['expect_ok'] else 'abort'
        lines.append(
            f"| {name} | {expected} | {len(rs)} | {n_pass} "
            f"| {100.0 * n_pass / len(rs):.0f}% "
            f"| {fmt(mean([r['nav_time'] for r in ok]), 1)} "
            f"| {fmt(mean([r['path_len'] for r in ok]))} "
            f"| {max(r['recoveries'] for r in rs)} |")

    failed = [r for r in rows if not r['passed']]
    lines += ['', '## Failures by category', '']
    if not failed:
        lines.append('No failures.')
    else:
        lines += ['| category | count |', '|---|---|']
        for cat, n in Counter(r['category'] for r in failed).most_common():
            lines.append(f'| {cat} | {n} |')
        lines += ['', '## Failure details', '',
                  '| round | case | outcome | error code | category |',
                  '|---|---|---|---|---|']
        for r in failed:
            lines.append(f"| {r['round']} | {r['name']} | {r['outcome']} "
                         f"| {r['code']}({r['code_name']}) | {r['category']} |")

    lines += ['', '## Category legend', '']
    lines += [f'- `{k}`: {v}' for k, v in LEGEND]
    return '\n'.join(lines) + '\n'
