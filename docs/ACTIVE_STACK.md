# 第六轮 · Cortex-M 活动栈执行跟踪

## 离线复算

在仓库根目录执行 `python tools/active_report.py`。Python 3.11 标准库即可。默认核验[完整轨迹](../results/2026-12-18-active/execution.zip)的 SHA-256、CRC、解码后的单次摘要、指令计数、栈范围、异常号、寄存器组、仪器设置及第三、四轮 ELF 摘要。重算[逐次结果](../results/2026-12-18-active/comparison.csv)和[峰值位置](../results/2026-12-18-active/summary.json)，同时检查[超时轨迹](../results/2026-12-18-active/timeouts.zip)与[超时表](../results/2026-12-18-active/timeouts.csv)。解释见[追踪文档](../TRACKING.md)。

## 重新采集

第七轮优化改变了 Rust 镜像摘要。复跑第六轮时须恢复第六轮对应 ELF，测量新固件请使用[第七轮脚本](../tools/stack_trials.py)或显式选择下述 `--rebuilt`。

沿用[验证环境](VALIDATION.md)和[移植环境](PORTS.md)，准备 target 下 cpp、rust、freertos、zephyr 四组功能版 ELF、pyelftools、Windows x64 原生 rustc 和 xPack QEMU 9.2.4。使用单核、插件 API v4 和动态链接的 GLib。每次请指定全新目录。

```powershell
python tools/active_trace.py --series --out target/trace/new
python tools/active_report.py --pack target/trace/new/selection.json --out target/trace/new-report
python tools/active_report.py --out target/trace/new-report
```

[采集器](../tools/active_trace.py)默认核对 ELF，只有明确测量其他构建时才加 `--rebuilt`。单项检查可用 `--systems rust --roles actuator`，省略 `--series` 只运行一次。完整报告要求 12 组各三次。批量模式仅在超时时重启，每组最多尝试 12 次，原目录保留，只有协议校验通过并正常退出的运行进入 selection.json。正式实验通过单项命令补跑，[原始选择清单](../results/2026-12-18-active/selection.json)记录对应目录。复跑时使用新生成的清单。不同主机的 UART 到达时刻可能不同。

- Monitor 确认启动与初始干燥，依次输入 65、25、65，检查湿、干、湿。
- Actuator 先干、湿并核对关阀确认，再设水量 0、干，核对缺水通知，最后设水量 1、干、湿并核对关阀确认。
- Gateway 串行发送 1000 个 32 B 请求，逐个验证完整的 54 B 响应。未加入第五轮的分片和异常帧测试。
- 四系统对同一应用使用相同的 icount。Monitor 和 Actuator 用 shift=8，Gateway 用 shift=5，均关闭 sleep。该设置便于在跟踪开销下推进虚拟时间，不能换算成论文的 50 MHz 性能。采集从复位至最后一次响应后 QMP 停机，结束时刻允许少量空闲指令。

## 记录格式和计算

[Rust 插件](../experiments/tools/trace_sp.rs)在每条客户机指令执行前读取 SP、MSP、PSP、xPSR 的 IPSR 位，仅在四元组变化或软件保存指令前后写记录。小端 `<Q6I` 依次为指令序号、前一条 PC、当前 PC、SP、MSP、PSP、IPSR，文件末尾另有 u64 总指令数。成功轨迹压缩前将序号转换为相邻差值，复算时累加还原。超时文件保留绝对序号。每个成功样本附寄存器快照和栈区元数据。轨迹支持重建栈深变化，未记录所有无变化指令的 PC。

[回放器](../experiments/tools/active_report.py)从首次进入已识别的应用或空闲 PSP 栈的线程模式开始计数。剔除启动和 Zephyr 建线程用的 main 栈。按物理栈归类，Kernel 为 MSP 栈顶减 MSP，包括常驻深度。User 为各独立 PSP 栈深度峰值之和，包含空闲栈，名字不表示权限级别。共享栈只算一次。异常自动入栈已体现在指针中。

C++、Rust 和 FreeRTOS 在切换路径以 R0 为 PSP 副本执行 `stmdb r0!, {r4-r11}`，写入的 32 B 不会同步改变 PSP。采集器定位该指令，回放在执行后计入这段空间，直到 PSP 变化或返回线程模式。Zephyr 在控制块保存这组寄存器。移植到其他切换代码时须重新核对指令语义。raw_psp_sum 提供仅看 PSP 的对照。

- total 为 Kernel 与 User 之和，用于估计本次负载各栈分别需要的容量，不保证覆盖未来最坏路径。
- joint 在所有参与栈都至少出现一次后，逐时刻相加 MSP 深度和各 PSP 栈最近深度，再取最大值。挂起线程按最后保存状态估算，未观测到的初始帧不作猜测。concurrent_user 只计这些 PSP 栈。
- summary 中 witness 的单栈记录给出指令序号、当前 PC、异常号及软件保存增量（若有），joint 另列 MSP 深度及各栈深度。PC 表示观察点，可能是引起变化的指令的下一条。表 VIII 的 Rust 对照取同应用 Tinkertoy 行。
