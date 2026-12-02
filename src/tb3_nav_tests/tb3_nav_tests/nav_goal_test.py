import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.node import Node


class NavGoalTest(Node):
    def __init__(self):
        super().__init__('nav_goal_test')
        self.declare_parameter('x', 0.5)
        self.declare_parameter('y', 0.0)
        self.client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self._last_log = 0.0

    def on_feedback(self, fb_msg):
        fb = fb_msg.feedback
        now = self.get_clock().now().nanoseconds / 1e9
        if now - self._last_log < 1.0:
            return
        self._last_log = now
        self.get_logger().info(
            f'remaining={fb.distance_remaining:.2f} m  '
            f'recoveries={fb.number_of_recoveries}')

    def run(self):
        if not self.client.wait_for_server(timeout_sec=10.0):
            self.get_logger().error('navigate_to_pose server not available')
            return 1

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.pose.position.x = self.get_parameter('x').value
        goal.pose.pose.position.y = self.get_parameter('y').value
        goal.pose.pose.orientation.w = 1.0

        send_future = self.client.send_goal_async(
            goal, feedback_callback=self.on_feedback)
        rclpy.spin_until_future_complete(self, send_future)
        handle = send_future.result()
        if not handle.accepted:
            self.get_logger().error('goal rejected')
            return 2

        self.get_logger().info('goal accepted')
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_future)
        res = result_future.result()

        ok = res.status == GoalStatus.STATUS_SUCCEEDED
        detail = res.result
        self.get_logger().info(
            f'finished: status={res.status} success={ok} '
            f'error_code={detail.error_code} error_msg="{detail.error_msg}"')
        return 0 if ok else 3


def main():
    rclpy.init()
    node = NavGoalTest()
    code = node.run()
    node.destroy_node()
    rclpy.shutdown()
    raise SystemExit(code)
