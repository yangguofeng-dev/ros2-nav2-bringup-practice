# ROS 2 Nav2 Bringup Practice

基于官方 TurtleBot3 + Nav2 仿真的 ROS 2 学习项目。本仓库不是官方代码，
只包含我自己编写的 bringup 功能包与实验记录。

## Environment

- Ubuntu 24.04 (WSL2)
- ROS 2 Jazzy
- TurtleBot3 (waffle), Nav2, Gazebo, RViz

## What I built

- `tb3_nav_bringup`: ament_python package
  - `launch/tb3_sim.launch.py`: wraps the official Nav2 simulation launch and
    exposes `params_file` as a launch argument
  - `params/nav2_params_dwb.yaml`: DWB local planner parameters
  - `cmd_vel_watch`: rclpy node that subscribes to `/cmd_vel` and logs
    linear/angular velocity with the peak linear speed

## Build and run

    cd ~/ros2_ws
    colcon build --packages-select tb3_nav_bringup
    source /opt/ros/jazzy/setup.bash
    source install/setup.bash
    export TURTLEBOT3_MODEL=waffle
    ros2 launch tb3_nav_bringup tb3_sim.launch.py

## Planned change test

- Troubleshooting notes (wrong YAML key, wrong plugin name, QoS, use_sim_time)
- C++ version of cmd_vel_watch
- Automated navigation tests

## tb3_nav_tests

Automated navigation tests for the Nav2 simulation.

- `nav_goal_test`: sends one `NavigateToPose` goal and prints feedback.
  Exit codes: 0 succeeded, 1 server unavailable, 2 goal rejected, 3 not succeeded.
  On failure it also prints the Nav2 `error_code`.
