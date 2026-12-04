"""Unit tests for metrics.py (pure functions, no ROS needed)."""
from types import SimpleNamespace

import pytest

from tb3_nav_tests.metrics import duration_sec, fmt, path_length


def test_path_length_empty_and_single_point():
    assert path_length([]) == 0
    assert path_length([(1.0, 2.0)]) == 0


def test_path_length_straight_and_corner():
    assert path_length([(0, 0), (3, 4)]) == pytest.approx(5.0)
    assert path_length([(0, 0), (3, 0), (3, 4)]) == pytest.approx(7.0)


def test_duration_sec():
    duration = SimpleNamespace(sec=2, nanosec=500_000_000)
    assert duration_sec(duration) == pytest.approx(2.5)


def test_fmt():
    assert fmt(None) == '-'
    assert fmt(1.23456) == '1.23'
    assert fmt(1.26, 1) == '1.3'
