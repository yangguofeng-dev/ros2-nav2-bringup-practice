# 01 导航节点一直 inactive,目标被拒绝

## 现象

- 测试程序发布了初始位姿,`map -> base_footprint` 的 TF 也出现了(`localized`)。
- 但 `bt_navigator` 始终不是 `active`,目标被拒绝(`Goal was rejected`)。
- 程序超时后触发生命周期 RESET + STARTUP 恢复,STARTUP 同样超时,最终退出码 2。

## 排查过程

1. `ros2 lifecycle get /bt_navigator` 显示 `inactive`。
2. 读仿真日志,找到 `lifecycle_manager_navigation` 的启动过程:
   `planner_server` 激活时 `global_costmap` 反复输出
   `Timed out waiting for transform from base_link to map to become available`。
3. 约 60 秒后日志出现:

        Failed to activate global_costmap because transform from base_link to map
        did not become available before timeout
        Failed to change state for node: planner_server
        Failed to bring up all requested nodes. Aborting bringup.

4. 对比时间戳:管理器放弃发生在仿真启动后约 60 秒;测试程序发布初始位姿是在启动约 17 分钟之后。

## 原因

没有初始位姿时,AMCL 不发布 `map` 坐标系的 TF,全局代价地图激活时一直等待该 TF,
等待约 60 秒超时,生命周期管理器放弃整个导航组的启动。
此后再发布初始位姿,TF 恢复了,但已经没有任何东西会再去激活这些节点。

动作服务器存在不等于节点已经 active。

## 处理

- 测试在仿真启动后立刻运行,并反复发布初始位姿直到 TF 出现,再轮询 `bt_navigator` 状态。
- 提供 `scripts/run_regression.sh`:新启动仿真后马上运行测试,避免错过这个约 60 秒的窗口。
- 把"环境没准备好"(退出码 2,`SETUP FAILED`)和"导航失败"分开,保证这种情况不会被误报。

## 验证

在全新启动的仿真上运行,自动定位约 2 秒后 TF 出现,再约 2 秒 `bt_navigator` 变为 `active`,
之后的多轮回归(DWB 15 轮、MPPI 10 轮、官方配置 5 轮)均未再出现该问题。

## 未确定

测试中的恢复分支(RESET 成功后 STARTUP)曾伴随 Nav2 容器进程崩溃
(日志中出现 `Magick: abort due to signal 11 (SIGSEGV)`,
发生在 `route_server` 重新配置之后)。只观察到一次,原因未确认,也没有复现。
