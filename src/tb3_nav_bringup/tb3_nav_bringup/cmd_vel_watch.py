import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist


class CmdVelWatch(Node):
    def __init__(self):
        super().__init__('cmd_vel_watch')
        self.max_x = 0.0
        self.create_subscription(Twist, '/cmd_vel', self.cb, 10)
        self.get_logger().info('watching /cmd_vel')

    def cb(self, msg):
        x = msg.linear.x
        if abs(x) > abs(self.max_x):
            self.max_x = x
        self.get_logger().info(
            f'x={x:.3f}  z={msg.angular.z:.3f}  max_x={self.max_x:.3f}')


def main():
    rclpy.init()
    node = CmdVelWatch()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()
