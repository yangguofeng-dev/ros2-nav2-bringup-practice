# Nav2 regression report (dwb)

- time: 2026-12-03 20:40:23
- rounds: 5
- environment setup: OK
- overall: 15/15 passed (100%)

## Per case

| case | expected | runs | passed | pass rate | mean nav time (s) | mean path (m) | max recoveries |
|---|---|---|---|---|---|---|---|
| reach_near | success | 5 | 5 | 100% | 14.0 | 2.56 | 0 |
| return_start | success | 5 | 5 | 100% | 17.6 | 2.85 | 0 |
| outside_map | abort | 5 | 5 | 100% | - | - | 0 |

## Failures by category

No failures.

## Category legend

- `PASS`: result matches expectation
- `BT_ABORT`: ABORTED with error_code 0: behavior-tree level failure (e.g. controller did not acknowledge follow_path in time)
- `PLANNER_ERROR`: ABORTED with a non-zero error code that was not expected
- `WRONG_ERROR_CODE`: expected failure happened, but with a different error code
- `SUCCEEDED_BUT_FAR`: Nav2 reported success but TF shows the robot far from the goal
- `UNEXPECTED_SUCCESS`: goal expected to fail but succeeded
- `TEST_TIMEOUT`: test program timeout (no accept or no result in time)
- `REJECTED`: goal rejected (navigation nodes not active?)
