#include <cmath>
#include <functional>
#include <memory>

#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"

class CmdVelWatchCpp : public rclcpp::Node
{
public:
  CmdVelWatchCpp()
  : Node("cmd_vel_watch_cpp"), peak_x_(0.0)
  {
    sub_ = this->create_subscription<geometry_msgs::msg::Twist>(
      "/cmd_vel", 10,
      std::bind(&CmdVelWatchCpp::cb, this, std::placeholders::_1));
    RCLCPP_INFO(this->get_logger(), "watching /cmd_vel");
  }

private:
  void cb(const geometry_msgs::msg::Twist & msg)
  {
    double x = msg.linear.x;
    if (std::abs(x) > std::abs(peak_x_)) {
      peak_x_ = x;
    }
    RCLCPP_INFO(
      this->get_logger(), "x=%.3f  z=%.3f  peak_x=%.3f",
      x, msg.angular.z, peak_x_);
  }

  rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr sub_;
  double peak_x_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<CmdVelWatchCpp>());
  rclcpp::shutdown();
  return 0;
}
