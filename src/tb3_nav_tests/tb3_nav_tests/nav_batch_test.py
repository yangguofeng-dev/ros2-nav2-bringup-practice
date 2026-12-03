"""Automated Nav2 regression test: localize, wait for activation, run goal cases.

Exit codes: 0 all cases passed, 1 some case failed, 2 setup failed.
"""
import math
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
from tf2_ros import Buffer, TransformListener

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


class NavBatchTest(Node):
    def __init__(self):
        super().__init__(
            'nav_batch_test',
            parameter_overrides=[
                Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.declare_parameter('init_x', -2.0)
        self.declare_parameter('init_y', -0.5)
        self.declare_parameter('init_yaw', 0.0)

        self.client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.init_pub = self.create_publisher(
            PoseWithCovarianceStamped, 'initialpose', 10)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.state_client = self.create_client(GetState, 'bt_navigator/get_state')
        self.manager_client = self.create_client(
            ManageLifecycleNodes, 'lifecycle_manager_navigation/manage_nodes')

    # ---------- helpers ----------
    def spin_for(self, sec):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.1)

    def wait_for_clock(self, timeout=15.0):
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

    # ---------- stage: navigation ----------
    def navigate(self, x, y):
        """Return (outcome, error_code, seconds)."""
        t0 = time.monotonic()
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = x
        goal.pose.pose.position.y = y
        goal.pose.pose.orientation.w = 1.0

        send_fut = self.client.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, send_fut, timeout_sec=ACCEPT_TIMEOUT)
        if not send_fut.done():
            return 'ACCEPT_TIMEOUT', -1, time.monotonic() - t0
        handle = send_fut.result()
        if not handle.accepted:
            return 'REJECTED', -1, time.monotonic() - t0

        result_fut = handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_fut, timeout_sec=RESULT_TIMEOUT)
        if not result_fut.done():
            cancel_fut = handle.cancel_goal_async()
            rclpy.spin_until_future_complete(self, cancel_fut, timeout_sec=5.0)
            return 'TIMEOUT', -1, time.monotonic() - t0
        res = result_fut.result()
        outcome = STATUS_NAMES.get(res.status, f'STATUS_{res.status}')
        return outcome, res.result.error_code, time.monotonic() - t0

    # ---------- main flow ----------
    def run(self):
        log = self.get_logger()
        if not self.wait_for_clock():
            log.error('SETUP FAILED: no /clock (is the simulation running?)')
            return 2
        if not self.client.wait_for_server(timeout_sec=15.0):
            log.error('SETUP FAILED: navigate_to_pose action server not found')
            return 2
        if not self.localize():
            log.error('SETUP FAILED: no TF map->base_footprint after initial pose')
            return 2
        self.spin_for(SETTLE_SEC)
        if not self.wait_for_nav_active():
            log.error('SETUP FAILED: bt_navigator never became active')
            return 2

        rows = []
        for name, x, y, expect_ok, expect_code in CASES:
            log.info(f'--- case {name}: goal=({x}, {y}) expect_success={expect_ok}')
            outcome, code, secs = self.navigate(x, y)
            got_ok = outcome == 'SUCCEEDED'
            passed = got_ok == expect_ok
            if passed and expect_code is not None:
                passed = code == expect_code
            code_name = ERROR_NAMES.get(code, str(code))
            log.info(f'    outcome={outcome} error_code={code}({code_name}) time={secs:.1f}s')
            rows.append((name, passed, outcome, code, code_name, secs))

        log.info('================ SUMMARY ================')
        for name, passed, outcome, code, code_name, secs in rows:
            mark = 'PASS' if passed else 'FAIL'
            log.info(f'{mark}  {name:14s} {outcome:10s} {code}({code_name}) {secs:.1f}s')
        n_pass = sum(1 for r in rows if r[1])
        log.info(f'{n_pass}/{len(rows)} passed')
        return 0 if n_pass == len(rows) else 1


def main():
    rclpy.init()
    node = NavBatchTest()
    code = node.run()
    node.destroy_node()
    rclpy.shutdown()
    raise SystemExit(code)
