#!/usr/bin/env bash
# One-click regression: launch the simulation, run nav_batch_test, shut everything down.
# Usage: scripts/run_regression.sh [extra launch args, e.g. params_file:=/path/to.yaml]
# Exit code = exit code of nav_batch_test (0 pass, 1 case failed, 2 setup failed).

source /opt/ros/jazzy/setup.bash
source "$HOME/ros2_ws/install/setup.bash"
export ROS_DOMAIN_ID=30
export TURTLEBOT3_MODEL=waffle
set -u

LOG_DIR="$HOME/nav_test_logs"
mkdir -p "$LOG_DIR"
STAMP=$(date +%Y%m%d_%H%M%S)
SIM_LOG="$LOG_DIR/sim_$STAMP.log"
TEST_LOG="$LOG_DIR/test_$STAMP.log"

if pgrep -f component_container_isolated > /dev/null; then
  echo "[run_regression] a Nav2 simulation is already running; stop it first." >&2
  exit 3
fi

cleanup() {
  if [ -n "${SIM_PID:-}" ] && kill -0 "$SIM_PID" 2>/dev/null; then
    echo "[run_regression] stopping simulation..."
    kill -INT -- "-$SIM_PID" 2>/dev/null
    for _ in $(seq 1 20); do
      kill -0 "$SIM_PID" 2>/dev/null || break
      sleep 1
    done
    kill -KILL -- "-$SIM_PID" 2>/dev/null
  fi
  if pgrep -f "component_container_isolated|gzserver|gz sim" > /dev/null; then
    echo "[run_regression] WARNING: leftover simulation processes still running" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

echo "[run_regression] starting simulation, log: $SIM_LOG"
setsid ros2 launch tb3_nav_bringup tb3_sim.launch.py "$@" > "$SIM_LOG" 2>&1 &
SIM_PID=$!

ros2 run tb3_nav_tests nav_batch_test --ros-args -p repeat:="${REPEAT:-1}" -p tag:="${TAG:-run}" 2>&1 | tee "$TEST_LOG"
CODE=${PIPESTATUS[0]}
echo "[run_regression] test exit code: $CODE (logs in $LOG_DIR)"
exit "$CODE"
