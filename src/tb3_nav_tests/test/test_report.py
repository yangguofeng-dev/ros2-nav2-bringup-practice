"""Unit tests for report.py (classification, CSV and Markdown output)."""
import csv

import pytest

from tb3_nav_tests.report import (
    CSV_FIELDS, build_markdown, classify, mean, write_csv)


def make_row(rnd, name, outcome='SUCCEEDED', code=0, passed=True, expect_ok=True,
             nav_time=10.0, final_err=0.2):
    return {
        'round': rnd, 'name': name, 'x': 0.5, 'y': 0.0, 'expect_ok': expect_ok,
        'outcome': outcome, 'code': code, 'code_name': 'NONE',
        'category': classify(outcome, code, expect_ok, passed), 'passed': passed,
        'nav_time': nav_time, 'path_len': 2.5, 'recoveries': 0,
        'final_err': final_err, 'wall_sec': 11.0,
    }


@pytest.mark.parametrize('outcome, code, expect_ok, passed, expected', [
    ('SUCCEEDED', 0, True, True, 'PASS'),
    ('ABORTED', 204, False, True, 'PASS'),
    ('ABORTED', 0, True, False, 'BT_ABORT'),
    ('ABORTED', 0, False, False, 'BT_ABORT'),
    ('ABORTED', 208, True, False, 'PLANNER_ERROR'),
    ('ABORTED', 206, False, False, 'WRONG_ERROR_CODE'),
    ('SUCCEEDED', 0, False, False, 'UNEXPECTED_SUCCESS'),
    ('SUCCEEDED', 0, True, False, 'SUCCEEDED_BUT_FAR'),
    ('TIMEOUT', -1, True, False, 'TEST_TIMEOUT'),
    ('ACCEPT_TIMEOUT', -1, True, False, 'TEST_TIMEOUT'),
    ('REJECTED', -1, True, False, 'REJECTED'),
    ('CANCELED', -1, True, False, 'OTHER'),
])
def test_classify(outcome, code, expect_ok, passed, expected):
    assert classify(outcome, code, expect_ok, passed) == expected


def test_mean_ignores_none():
    assert mean([]) is None
    assert mean([None, None]) is None
    assert mean([1.0, None, 3.0]) == pytest.approx(2.0)


def test_markdown_counts_and_categories():
    rows = [
        make_row(1, 'a'),
        make_row(2, 'a'),
        make_row(3, 'a', outcome='ABORTED', code=0, passed=False, nav_time=5.0),
    ]
    text = build_markdown(rows, 'demo', 3, '2026-01-01 00:00:00')
    assert 'overall: 2/3 passed (67%)' in text
    # failed run must not enter the mean nav time (only SUCCEEDED rows do)
    assert '| a | success | 3 | 2 | 67% | 10.0 |' in text
    assert '| BT_ABORT | 1 |' in text


def test_markdown_when_setup_failed():
    text = build_markdown([], 'demo', 1, 't', setup_error='no clock')
    assert 'FAILED (no clock)' in text
    assert 'No navigation case was executed' in text


def test_write_csv_header_and_empty_values(tmp_path):
    path = tmp_path / 'out.csv'
    write_csv([make_row(1, 'a'), make_row(1, 'b', final_err=None)], str(path))
    with open(path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        assert reader.fieldnames == CSV_FIELDS
    assert len(rows) == 2
    assert rows[1]['final_err_m'] == ''
