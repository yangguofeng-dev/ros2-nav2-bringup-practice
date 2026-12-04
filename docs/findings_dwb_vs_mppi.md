# DWB 与 MPPI 对比(同一套自动化回归测试)

环境:WSL2 Ubuntu 24.04、ROS 2 Jazzy、TurtleBot3 waffle、Nav2 官方仿真。
方法:`scripts/run_regression.sh` 每次新启动仿真,运行 `nav_batch_test` 重复 N 轮,
每轮 3 个用例(近处目标、返回起点、地图外目标)。原始数据见 `docs/reports/`。

## 结果

三个配置的通过率都是 100%,但质量差异很大。完整对比见 `docs/reports/comparison.md`。

| 配置 | 轮数 | reach_near 平均耗时 | 最大恢复次数 | return_start 平均耗时 |
|---|---|---|---|---|
| dwb | 10 | 13.5 s | 0 | 17.6 s |
| mppi(改过参数) | 10 | 59.4 s | 5 | 23.8 s |
| official(官方 MPPI) | 5 | 55.1 s | 5 | 13.4 s |

只看通过率无法区分它们,耗时和恢复次数才能。

## 已证实

- MPPI 在 reach_near 上多次触发控制器的 `Failed to make progress`
  (进展检查:10 秒内移动不足 0.5 m),行为树随后执行恢复行为。
- 官方原版 MPPI 参数同样如此,所以原因不在我改的三个参数
  (`vx_max` 0.5->0.15,局部/全局 `inflation_radius` 0.7->1.2)。
- 观察到速度指令在运行约 13 秒后降到接近 0 并持续数秒,即控制器自己给出了"几乎不动"的输出。

## 推断(有数据支持,未单独验证)

- return_start 上改过参数的 MPPI 比官方慢(23.8 s 对 13.4 s),与速度上限降到 0.15 m/s 吻合。
  官方组只有 5 轮,样本小。

## 未确定

- MPPI 在 reach_near 上停住的根本原因。可能的方向:采样式控制器在狭窄处的局部最优。
  需要在 RViz 中观察停住位置和局部代价地图后才能判断。
- 偶发的系统负载对结果的影响。曾有一次 `follow_path` 应答超时导致 ABORTED,
  日志中同时出现控制器和规划器"未达到期望频率"的告警,但未测量 CPU 占用。
