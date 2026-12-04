# 02 偶发的 ABORTED 且 error_code 为 0

## 现象

一键脚本第一次运行时,`return_start` 用例失败:

    outcome=ABORTED error_code=0(NONE)   nav_time=11.8s  path=2.50m

机器人已走约 2.50 m(该路线约 2.85 m)时被中止。紧接着第二次运行全部通过。

## 证据

仿真日志中:

    [bt_navigator] Timed out while waiting for action server to acknowledge goal request for follow_path
    [bt_navigator] Goal failed

同一时间段,控制器和规划器都输出
`Control loop missed its desired rate of 20 Hz` 与 `Planner loop missed its desired rate`。
随后大量的 `CRITICAL FAILURE ... IS DOWN` 是脚本关闭仿真时的正常关闭噪声,不是故障原因。

## 判断

- 事实:行为树向控制器发送 `follow_path` 目标后,没有在超时内得到应答,导航被判失败。
  失败发生在行为树层面,所以没有具体的规划错误码(`error_code=0`)。
- 推断:仿真、RViz 和 Nav2 同时运行,系统负载造成内部应答超时。
  依据是同期的频率告警;**没有测量 CPU 占用,所以只是推断。**

## 处理

- 不靠"失败了再跑一次"掩盖:增加重复轮数 `repeat`,用通过率量化。
- 报告中增加失败分类 `BT_ABORT`(`ABORTED` 且错误码为 0),把这类失败和规划器报错区分开。

## 状态

之后的运行(DWB 15 轮、MPPI 10 轮、官方配置 5 轮,共 90 个用例执行)均未再出现。
观察样本很小,不能据此说明问题已经消失。
