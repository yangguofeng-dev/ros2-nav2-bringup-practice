"""Compare several regression CSV reports (one per parameter set).

Usage: nav_compare report_dwb_*.csv report_mppi_*.csv > comparison.md
"""
import csv
import re
import sys

from tb3_nav_tests.metrics import fmt
from tb3_nav_tests.report import mean


def _num(text):
    return float(text) if text != '' else None


def load(path):
    """Return (tag, rows). The tag comes from the file name report_<tag>_<time>.csv."""
    m = re.search(r'report_(.+)_\d{8}_\d{6}\.csv$', path)
    tag = m.group(1) if m else path
    with open(path, newline='', encoding='utf-8') as f:
        return tag, list(csv.DictReader(f))


def build_table(reports):
    cases = list(dict.fromkeys(r['case'] for _, rows in reports for r in rows))
    lines = ['| case | config | runs | pass rate | mean nav time (s) | min | max '
             '| mean path (m) | mean recoveries |',
             '|---|---|---|---|---|---|---|---|---|']
    for case in cases:
        for tag, rows in reports:
            rs = [r for r in rows if r['case'] == case]
            if not rs:
                continue
            ok = [r for r in rs if r['outcome'] == 'SUCCEEDED']
            times = [_num(r['nav_time_s']) for r in ok]
            n_pass = sum(1 for r in rs if r['passed'] == 'True')
            lines.append(
                f"| {case} | {tag} | {len(rs)} "
                f"| {100.0 * n_pass / len(rs):.0f}% "
                f"| {fmt(mean(times), 1)} "
                f"| {fmt(min(times) if times else None, 1)} "
                f"| {fmt(max(times) if times else None, 1)} "
                f"| {fmt(mean([_num(r['path_len_m']) for r in ok]))} "
                f"| {fmt(mean([float(r['recoveries']) for r in ok]), 1)} |")
    return '\n'.join(lines) + '\n'


def main(argv=None):
    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print('usage: nav_compare report_<tag>_<time>.csv [more.csv ...]', file=sys.stderr)
        raise SystemExit(2)
    print(build_table([load(p) for p in paths]))
