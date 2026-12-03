"""Automated Nav2 regression test: localize, wait for activation, run goal cases N rounds.

Exit codes: 0 all cases passed, 1 some case failed, 2 setup failed.
Writes a CSV and a Markdown report into report_dir.
"""
import math
import os
import time

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseWithCovarianceStamped
from lifecycle_msgs.msg import State
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav2_msgs.srv import ManageLifecycleNodes
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.time import Time
from tf2_ros import Buffer, TransformException, TransformListener

from tb3_nav_tests.metrics import duration_sec, fmt, path_length
from tb3_nav_tests.report import build_markdown, classify, write_csv

# name, goal x, goal y, expect success, expected error_code (None = do not check)
CASES = [
    ('reach_near', 0.5, 0.0, True, None),
    ('return_start', -2.0, -0.5, True, None),
    ('outside_map', 50.0, 50.0, False, 204),
]

STATUS_NAMES = {
    GoalStatus.STATUS_SUCCEEDED: 'SUCCEEDED',
    GoalStatus.STATUS_CANCELED: 'CANCELED',
    GoalStatus.STATUS_ABORTED: 'ABORTED',
}

ERROR_NAMES = {
    0: 'NONE', 200: 'UNKNOWN', 201: 'INVALID_PLANNER', 202: 'TF_ERROR',
    203: 'START_OUTSIDE_MAP', 204: 'GOAL_OUTSIDE_MAP', 205: 'START_OCCUPIED',
    206: 'GOAL_OCCUPIED', 207: 'TIMEOUT', 208: 'NO_VALID_PATH',
}

SETTLE_SEC = 2.0          # let costmaps fill after localization
ACCEPT_TIMEOUT = 10.0     # wait for goal accept/reject
RESULT_TIMEOUT = 120.0    # wait for navigation result
MAX_FINAL_ERR = 0.35      # xy_goal_tolerance 0.25 + margin (meters)


class NavBatchTest(Node):
    def __init__(self):
        super().__init__(
            'nav_batch_test',
            parameter_overrides=[
                Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.declare_parameter('init_x', -2.0)
        self.declare_parameter('init_y', -0.5)
        self.declare_parameter('init_yaw', 0.0)
        self.declare_parameter('repeat', 1)
        self.declare_parameter('tag', 'run')
        self.declare_parameter('report_dir', '~/nav_test_reports')

        self.client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.init_pub = self.create_publisher(
            PoseWithCovarianceStamped, 'initialpose', 10)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.state_client = self.create_client(GetState, 'bt_navigator/get_state')
        self.manager_client = self.create_client(
            ManageLifecycleNodes, 'lifecycle_manager_navigation/manage_nodes')
        self._reset_feedback()

    # ---------- helpers ----------
    def spin_for(self, sec):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.1)

    def wait_for_clock(self, timeout=60.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.get_clock().now().nanoseconds > 0:
                return True
            rclpy.spin_once(self, timeout_sec=0.1)
        return False

    def localized(self):
        return self.tf_buffer.can_transform('map', 'base_footprint', Time())

    # ---------- stage: localization ----------
    def publish_initial_pose(self):
        yaw = self.get_parameter('init_yaw').value
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose.position.x = self.get_parameter('init_x').value
        msg.pose.pose.position.y = self.get_parameter('init_y').value
        msg.pose.pose.orientation.z = math.sin(yaw / 2.0)
        msg.pose.pose.orientation.w = math.cos(yaw / 2.0)
        msg.pose.covariance[0] = 0.25
        msg.pose.covariance[7] = 0.25
        msg.pose.covariance[35] = 0.0685
        self.init_pub.publish(msg)

    def localize(self, timeout=30.0):
        self.spin_for(1.0)  # let TF listener receive data
        if self.localized():
            self.get_logger().info('already localized, skip initial pose')
            return True
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.publish_initial_pose()
            self.get_logger().info('published initial pose, waiting for TF map->base_footprint')
            self.spin_for(1.0)
            if self.localized():
                self.get_logger().info('localized')
                return True
        return False

    # ---------- stage: lifecycle ----------
    def nav_is_active(self):
        if not self.state_client.wait_for_service(timeout_sec=1.0):
            return False
        fut = self.state_client.call_async(GetState.Request())
        rclpy.spin_until_future_complete(self, fut, timeout_sec=2.0)
        if not fut.done() or fut.result() is None:
            return False
        return fut.result().current_state.id == State.PRIMARY_STATE_ACTIVE

    def call_manager(self, command, timeout):
        if not self.manager_client.wait_for_service(timeout_sec=5.0):
            return None
        req = ManageLifecycleNodes.Request()
        req.command = command
        fut = self.manager_client.call_async(req)
        rclpy.spin_until_future_complete(self, fut, timeout_sec=timeout)
        if not fut.done():
            return None
        return fut.result().success

    def poll_active(self, timeout):
        end = time.monotonic() + timeout
        last_log = 0.0
        while time.monotonic() < end:
            if self.nav_is_active():
                return True
            if time.monotonic() - last_log > 5.0:
                self.get_logger().info('waiting for bt_navigator to become active...')
                last_log = time.monotonic()
            self.spin_for(1.0)
        return False

    def wait_for_nav_active(self):
        if self.poll_active(40.0):
            self.get_logger().info('bt_navigator is active')
            return True
        self.get_logger().warn('not active after 40s, trying RESET + STARTUP')
        ok_reset = self.call_manager(ManageLifecycleNodes.Request.RESET, 30.0)
        ok_start = self.call_manager(ManageLifecycleNodes.Request.STARTUP, 60.0)
        self.get_logger().info(f'recovery: reset={ok_reset} startup={ok_start}')
        if self.poll_active(60.0):
            self.get_logger().info('bt_navigator is active after recovery')
            return True
        return False

    # ---------- stage: navigation + metrics ----------
    def _reset_feedback(self):
        self._points = []
        self._nav_time = None
        self._recoveries = 0

    def on_feedback(self, msg):
        fb = msg.feedback
        p = fb.current_pose.pose.position
        self._points.append((p.x, p.y))
        self._nav_time = duration_sec(fb.navigation_time)
        self._recoveries = max(self._recoveries, fb.number_of_recoveries)

    def final_error(self, gx, gy):
        """Distance from robot (measured by TF) to the goal, or None."""
        self.spin_for(0.5)
        try:
            t = self.tf_buffer.lookup_transform('map', 'base_footprint', Time())
        except TransformException:
            return None
        p = t.transform.translation
        return math.hypot(p.x - gx, p.y - gy)

    def navigate(self, x, y):
        """Send one goal and return a dict of outcome + metrics."""
        self._reset_feedback()
        t0 = time.monotonic()
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = x
        goal.pose.pose.position.y = y
        goal.pose.pose.orientation.w = 1.0

        result = {'outcome': None, 'code': -1}
        send_fut = self.client.send_goal_async(
            goal, feedback_callback=self.on_feedback)
        rclpy.spin_until_future_complete(self, send_fut, timeout_sec=ACCEPT_TIMEOUT)
        if not send_fut.done():
            result['outcome'] = 'ACCEPT_TIMEOUT'
        elif not send_fut.result().accepted:
            result['outcome'] = 'REJECTED'
        else:
            handle = send_fut.result()
            result_fut = handle.get_result_async()
            rclpy.spin_until_future_complete(
                self, result_fut, timeout_sec=RESULT_TIMEOUT)
            if not result_fut.done():
                cancel_fut = handle.cancel_goal_async()
                rclpy.spin_until_future_complete(self, cancel_fut, timeout_sec=5.0)
                result['outcome'] = 'TIMEOUT'
            else:
                res = result_fut.result()
                result['outcome'] = STATUS_NAMES.get(res.status, f'STATUS_{res.status}')
                result['code'] = res.result.error_code

        result['wall_sec'] = time.monotonic() - t0
        result['nav_time'] = self._nav_time
        result['path_len'] = path_length(self._points) if self._points else None
        result['recoveries'] = self._recoveries
        succeeded = result['outcome'] == 'SUCCEEDED'
        result['final_err'] = self.final_error(x, y) if succeeded else None
        return result

    # ---------- main flow ----------
    def setup(self):
        """Prepare the environment. Return None if ready, else a reason string."""
        if not self.wait_for_clock():
            return 'no /clock (is the simulation running?)'
        if not self.client.wait_for_server(timeout_sec=60.0):
            return 'navigate_to_pose action server not found'
        if not self.localize():
            return 'no TF map->base_footprint after initial pose'
        self.spin_for(SETTLE_SEC)
        if not self.wait_for_nav_active():
            return 'bt_navigator never became active'
        return None

    def run_case(self, rnd, name, x, y, expect_ok, expect_code):
        log = self.get_logger()
        log.info(f'--- round {rnd} case {name}: goal=({x}, {y}) expect_success={expect_ok}')
        r = self.navigate(x, y)
        got_ok = r['outcome'] == 'SUCCEEDED'
        passed = got_ok == expect_ok
        if passed and expect_code is not None:
            passed = r['code'] == expect_code
        if passed and got_ok:
            # independent check: robot must really be near the goal
            passed = r['final_err'] is not None and r['final_err'] <= MAX_FINAL_ERR
        r.update(round=rnd, name=name, x=x, y=y, expect_ok=expect_ok, passed=passed)
        r['code_name'] = ERROR_NAMES.get(r['code'], str(r['code']))
        r['category'] = classify(r['outcome'], r['code'], expect_ok, passed)
        log.info(f"    outcome={r['outcome']} error_code={r['code']}({r['code_name']}) "
                 f"category={r['category']}")
        return r

    def write_reports(self, rows, repeat, tag, setup_error):
        out_dir = os.path.expanduser(self.get_parameter('report_dir').value)
        os.makedirs(out_dir, exist_ok=True)
        stamp = time.strftime('%Y%m%d_%H%M%S')
        base = os.path.join(out_dir, f'report_{tag}_{stamp}')
        write_csv(rows, base + '.csv')
        with open(base + '.md', 'w', encoding='utf-8') as f:
            f.write(build_markdown(
                rows, tag, repeat, time.strftime('%Y-%m-%d %H:%M:%S'), setup_error))
        self.get_logger().info(f'report written: {base}.csv / {base}.md')

    def run(self):
        log = self.get_logger()
        repeat = int(self.get_parameter('repeat').value)
        tag = self.get_parameter('tag').value

        setup_error = self.setup()
        rows = []
        if setup_error is None:
            for rnd in range(1, repeat + 1):
                log.info(f'===== round {rnd}/{repeat} =====')
                for case in CASES:
                    rows.append(self.run_case(rnd, *case))
                self.spin_for(1.0)
        else:
            log.error(f'SETUP FAILED: {setup_error}')

        log.info('================ SUMMARY ================')
        log.info(f"{'result':6s} {'rnd':>3s} {'case':13s} {'outcome':10s} {'code':22s} "
                 f"{'nav_s':>6s} {'path_m':>6s} {'recov':>5s} {'err_m':>6s}  category")
        for r in rows:
            mark = 'PASS' if r['passed'] else 'FAIL'
            code = f"{r['code']}({r['code_name']})"
            log.info(f"{mark:6s} {r['round']:>3d} {r['name']:13s} {r['outcome']:10s} "
                     f"{code:22s} {fmt(r['nav_time'], 1):>6s} {fmt(r['path_len']):>6s} "
                     f"{r['recoveries']:>5d} {fmt(r['final_err']):>6s}  {r['category']}")
        n_pass = sum(1 for r in rows if r['passed'])
        log.info(f'{n_pass}/{len(rows)} passed')
        self.write_reports(rows, repeat, tag, setup_error)

        if setup_error is not None:
            return 2
        return 0 if n_pass == len(rows) else 1


def main():
    rclpy.init()
    node = NavBatchTest()
    code = node.run()
    node.destroy_node()
    rclpy.shutdown()
    raise SystemExit(code)
