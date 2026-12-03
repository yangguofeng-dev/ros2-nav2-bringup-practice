"""Pure helper functions (no ROS needed, easy to unit test)."""
import math


def path_length(points):
    """Sum of distances between consecutive (x, y) points."""
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def duration_sec(duration_msg):
    """Convert builtin_interfaces/Duration to float seconds."""
    return duration_msg.sec + duration_msg.nanosec * 1e-9


def fmt(value, digits=2):
    """Format a number, or '-' when the metric is not available."""
    return '-' if value is None else f'{value:.{digits}f}'
