# ROS 2 Nav2 自动化导航回归测试

[![ci](https://github.com/yangguofeng-dev/ros2-nav2-bringup-practice/actions/workflows/ci.yml/badge.svg)](https://github.com/yangguofeng-dev/ros2-nav2-bringup-practice/actions/workflows/ci.yml)

基于官方 TurtleBot3 + Nav2 仿真的 ROS 2 实践项目。本仓库不是官方代码,
只包含我自己编写的功能包、测试脚本和实验记录。

核心内容:一套**自动化导航回归测试**。仿真启动后无需人工操作,自动完成定位、
等待导航就绪、发送多个目标点,并输出带失败分类的 CSV / Markdown 报告,
用来量化比较不同的 Nav2 参数配置。

## 环境

- Ubuntu 24.04 (WSL2)、ROS 2 Jazzy、Gazebo、RViz
- TurtleBot3 (waffle)、Nav2 官方仿真

## 仓库结构

| 路径 | 内容 |
|---|---|
| `src/tb3_nav_bringup` | ament_python 包:自己的 launch(封装官方仿真并暴露 `params_file`)、参数文件、`cmd_vel_watch` 节点 |
| `src/tb3_cpp_demo` | `cmd_vel_watch` 的 C++ 对照实现(ament_cmake),输出与 Python 版一致 |
| `src/tb3_nav_tests` | 自动化测试包,见下文 |
| `scripts/run_regression.sh` | 一键回归:启动仿真、运行测试、关闭仿真 |
| `docs/reports/` | 各配置的原始数据(CSV)与报告(Markdown) |
| `docs/findings_dwb_vs_mppi.md` | 对比结论,区分已证实、推断、未确定 |
| `docs/troubleshooting/` | 排查记录 |

## 测试包 tb3_nav_tests

| 入口 | 作用 |
|---|---|
| `nav_goal_test` | 发送一个 `NavigateToPose` 目标并打印反馈 |
| `nav_batch_test` | 自动定位、等待导航激活、执行多个用例、重复多轮、写报告 |
| `nav_compare` | 把多份 CSV 合成一张对比表 |

`nav_batch_test` 的流程:

1. 等待 `/clock`(`use_sim_time`)和 `navigate_to_pose` 动作服务器
2. 反复发布初始位姿,直到 `map -> base_footprint` 的 TF 出现
3. 轮询 `bt_navigator` 是否为 `active`;超时则尝试生命周期 RESET + STARTUP 恢复
4. 依次发送目标点,每个目标有接受超时、结果超时,超时则取消
5. 记录指标:导航耗时(仿真时间)、路径长度、恢复次数、最终位置误差
6. 写入 CSV 与 Markdown 报告

用例:

| 用例 | 目标 | 预期 |
|---|---|---|
| `reach_near` | (0.5, 0.0) | 成功 |
| `return_start` | (-2.0, -0.5) | 成功 |
| `outside_map` | (50, 50) | 失败,`error_code` 为 204 (`GOAL_OUTSIDE_MAP`) |

退出码:0 全部通过,1 有用例失败,2 环境未就绪(SETUP FAILED)。

### 设计要点

- **环境失败与导航失败分开**:退出码 2 表示没法测,不会误报成导航失败。
- **独立验证**:Nav2 报告成功后,再用 TF 测量机器人与目标的距离(阈值 0.35 m,
  配置的 `xy_goal_tolerance` 为 0.25),防止"虚假成功"。
- **失败分类**:`BT_ABORT`(失败但错误码为 0,行为树层面)、`PLANNER_ERROR`、
  `WRONG_ERROR_CODE`、`SUCCEEDED_BUT_FAR`、`UNEXPECTED_SUCCESS`、`TEST_TIMEOUT`、`REJECTED`。
- **用重复轮数量化稳定性**,而不是靠"失败了再跑一次"掩盖偶发问题。
- **纯计算逻辑与 ROS 解耦**(`metrics.py`、`report.py`、`compare_reports.py`),
  因此可以脱离仿真做单元测试。

## 使用

    cd ~/ros2_ws
    colcon build
    source /opt/ros/jazzy/setup.bash
    source install/setup.bash
    export TURTLEBOT3_MODEL=waffle

    # 一键回归(默认 1 轮、默认参数)
    ./scripts/run_regression.sh

    # 重复 10 轮,指定参数文件,并给结果打标签
    REPEAT=10 TAG=mppi ./scripts/run_regression.sh \
      params_file:=$HOME/ros2_ws/src/tb3_nav_bringup/params/nav2_params.yaml

    # 对比多份报告
    ros2 run tb3_nav_tests nav_compare docs/reports/report_dwb_*.csv docs/reports/report_mppi_*.csv

报告写入 `~/nav_test_reports/`,日志写入 `~/nav_test_logs/`。

注意:导航节点启动后只会等待初始位姿约 60 秒,因此测试必须在仿真启动后立即运行,
`run_regression.sh` 已按此设计(详见 `docs/troubleshooting/`)。

## 结果摘要

同一套测试、同一张地图,三个配置通过率都是 100%,但质量差异明显:

| 配置 | 轮数 | reach_near 平均耗时 | 最大恢复次数 | return_start 平均耗时 |
|---|---|---|---|---|
| dwb | 10 | 13.5 s | 0 | 17.6 s |
| mppi(改过参数) | 10 | 59.4 s | 5 | 23.8 s |
| official(官方 MPPI) | 5 | 55.1 s | 5 | 13.4 s |

要点:只看通过率无法区分配置;官方原版 MPPI 同样出现 `reach_near` 变慢,
说明原因不在我修改的三个参数(`vx_max`、两处 `inflation_radius`)。
停住的根本原因尚未确定,详见 [docs/findings_dwb_vs_mppi.md](docs/findings_dwb_vs_mppi.md)。

## 自动检查

GitHub Actions 对每次推送运行 `flake8` 和 22 个单元测试(覆盖路径长度计算、
失败分类、CSV/Markdown 生成、对比表)。CI 不运行仿真:仿真需要 ROS、Gazebo 和图形环境,
成本高且不稳定,所以仿真回归只在本地运行。

## 局限

- 单一地图、单一机器人、三个用例,样本量小(每个配置 5 到 10 轮)。
- 运行时仿真、RViz 和 Nav2 同时运行,偶发的负载会影响结果(见排查记录 02)。
- MPPI 变慢的根本原因未确定。
- 生命周期 RESET + STARTUP 恢复分支在一次运行中伴随容器崩溃,原因未确认。
