# cam-imu-sync · 单目-惯性 SLAM 的相机 / IMU 确定性时间同步

[![tests](https://github.com/kanuba0814/cam-imu-sync/actions/workflows/test.yml/badge.svg)](https://github.com/kanuba0814/cam-imu-sync/actions/workflows/test.yml)

实验室项目（2026.02 – 2026.05）。硬件是 USB 相机（640×480 @ 30 fps）加 Yesense H30 IMU（200 Hz），软件栈为 ROS 2 Humble、usb_cam、yesense_ros2 和 ORB-SLAM3，用 Kalibr 做 IMU-相机标定。

## 问题与结果

用 Kalibr 标定时发现：同一次启动内 timeshift 很稳定，**但每次重启后都会随机跳变，范围接近 1 秒**。空间外参可信，时间标定却完全不能用。

根因是两个驱动各自取 ROS 时间，两个时间域的启动锚点都是随机的。最终方案（Phase 1A）：

- IMU 驱动在帧解码时刻记录 `steady_clock`，新增 `/imu/raw_hw` 消息（驱动修改见 `patches/yesense_ros2/`）；
- 同步节点用**同一个** `steady_ns → ROS 时间`映射函数重写相机和 IMU 的 header，offset 在启动时固定；
- 加入启动状态机（WAIT_IMU_READY → WAIT_CAM_STABLE → WAIT_FIRST_SYNC → READY），并在同一时钟域内插值 IMU。

| 指标 | 无同步 | sync v1 | steady + 驱动改造 | **Phase 1A** |
|---|:---:|:---:|:---:|:---:|
| bag 数 / 启动次数 | 11 / ~6 | 4 / 4 | 18 / 7 | **10 / 5** |
| 跨启动 timeshift 极差 | ~972 ms | ~191 ms | 924.6 ms | **2.48 ms** |
| timeshift 标准差 | 342 ms | 80 ms | 251 ms | **0.74 ms** |

这张表由 `python3 scripts/timeshift_stats.py` 从 `workspace/kalibr/config/` 下的 Kalibr 输出直接算出，`tests/test_timeshift_stats.py` 在 CI 里逐项核对（04、06 两次录制的输出里没有 timeshift 字段，不计入）。需要说明的是，它们衡量的是每次启动之间 timeshift 估计值的离散程度；Phase 1A 的平均 timeshift 约为 −15.7 ms，所以 2.48 ms 不是绝对同步误差。

完整的迭代过程和全部标定数据见 [`workspace/report/imu_cam_deterministic_sync_report.md`](workspace/report/imu_cam_deterministic_sync_report.md)。

后续在 ORB-SLAM3 回放中排查频繁 reset。最初的做法是在封装层不断加门控，排障记录一直编到第 165 号（假设、证据、工具修改和审计混在一起，其中 64–89 号没有公开），回放仍然不稳定。后来回到 ORB-SLAM3 本身看：那段 bag 开头约 84 s 相机几乎没有运动，单目初始化反复失败，封装层的门控改变不了这一点。这是目前的根因判断，具体阈值和 reset 调用路径之间的对应关系还没有逐行核实。这条弯路和结论都记在 [`debug_runs/fix_until_stable/200_root_cause_correction_and_deprecation.md`](debug_runs/fix_until_stable/200_root_cause_correction_and_deprecation.md)，相应的修复在 [ORB_SLAM3_ROS2](https://github.com/kanuba0814/ORB_SLAM3_ROS2) fork 中。

源码核对（子模块固定版本 `331cc02`）：两视图初始化要求视差大于 `minParallax = 1.0`，单位是**角度**（`src/TwoViewReconstruction.cc:116`，第 895 行用 `acos(...)*180/π` 计算），原根因文档写成了 “1.0 px”，单位写错了；IMU 单目模式下，参考帧超过 1.0 s 还没完成初始化就会被丢弃重来（`src/Tracking.cc:2503`）。日志里那组 0.02–0.49 的视差值是否同样以度为单位，还没有核实。

## 目录

```text
src/cam_imu_sync/          同步节点：sync_manager（统一时钟映射与状态机）、fixed_rate_resampler、diagnostics
src/imu_tf_broadcaster/    IMU 姿态 TF 广播
patches/yesense_ros2/      对厂商 IMU 驱动的 6 个补丁（驱动本身不在本仓库中分发）
tools/、scripts/           bag 审计与稳态实验分析脚本
debug_runs/                ORB-SLAM3 稳定性排查的逐步记录
workspace/report/          确定性同步报告与简报
workspace/docs/            同步节点设计文档与第二轮稳态方案
workspace/kalibr/          Kalibr camchain / imucam 标定结果与脚本
workspace/goal/            给 Agent 的 ORB-SLAM3 排查目标说明
```

## 运行测试

```bash
bash scripts/ci-tests.sh   # 同步逻辑 48 个用例 + 表格复算 3 个用例，不需要 ROS
```

节点配置测试（8 个，需要 rclpy）在 CI 的 `ros:humble` 容器里单独运行。完整构建需要 ROS 2 Humble：`colcon build --packages-select cam_imu_sync imu_tf_broadcaster`。

## 与 AI Agent 的协作方式

- 工作区规则写在 [`workspace/AGENTS.md`](workspace/AGENTS.md) 和 [`workspace/CLAUDE.md`](workspace/CLAUDE.md)：ROS 包只能在指定容器里构建和测试，lint 失败视为阻塞，每个提交只做一件事，并且必须附上实际运行过的验证命令。
- 排查 ORB-SLAM3 时，我先把目标和验收条件写成 [`workspace/goal/orbDebugGoalV2.md`](workspace/goal/orbDebugGoalV2.md)，再让 Agent 按“假设 → 修改 → 回放验证”循环推进。某条假设被证伪后，结论也会写回文档（例如 `docs: deprecate fix_until_stable iteration; record real root cause`）。

## 开发历史

文档里引用的提交哈希（例如 `b9f5b58`）来自整理前的历史，原始提交有本地备份。


`main` 是按日期排列的 11 个里程碑：v1 延迟同步（03-29）→ steady clock 时间线分析（04-24）→ 固定频率重采样和单元测试（05-13）→ ORB-SLAM3 回放排查，包括被否掉的假设（05-14 至 05-15）→ 根因修正（05-15）→ 标定结果和报告（09-28）。

`archive/wip-single-node-sync` 标签保留了发布时工作区里的简化单文件版本，它没有合进主线。
