# Monitor 的 SysTick 性能回退修复

2026-12-19。以 [R9](https://github.com/le-monde-bleu/tinkertoy-rs/commit/3abd38a3b7487e1a3522cc991fa740f4da0c43f1) 为资源上限，以 R0 的普通 SysTick 路径为性能目标。上一轮[补测](CHECK_COST.md)查明，R3 的绑定复用改变了公共返回路径的机器码，R9 在 lsls 与 beq 之间多出一条 cmp。

## 修改与安全边界

[Device::route](../systems/common/arm/mod.rs) 的 Monitor 分支先比较 ticks 与 5000 − 1。命中则清零并投递 Id(1)，否则递增。计数器从 0 开始，只有此分支更新。对于 0 至 4998，旧版和新版都得到原值加一且不投递。对于 4999，两者均先将计数器置零再投递。因此每次更新后仍处于 0 至 4999，递增不会溢出。没有改动时钟频率、事件注册、队列、异常帧验证或栈切换逻辑。

当前镜像仍有 0x1052 的 cmp。修复利用 0x0fd8 的 ldrh 已将计数器零扩展这一事实，先比较原值，普通路径递增后只需 strh 写回，省掉 R9 的 uxth。达到周期时无须先递增并写回 5000。两处判断均保留原有的安全语义。另试的倒计时和禁止内联 sensor::sibling 分别使 Flash 达到 5701 B、5705 B，超过 R9 上限，未采用。

## 等次数对照

[回放脚本](../tools/checks/tick.py)读取 QEMU 的压缩寄存器跟踪。从首次任务开始，按 IPSR 15 的每个完整连续区间计算客体指令数。各组三次冷启动，均截取前 15000 次 SysTick，包含 14997 次普通处理和 3 次投递。三轮均验证长路径恰好出现在第 5000、10000、15000 次，串口应用交互也必须通过。固定窗口可以排除启动后等待时间变化导致的 tick 次数差异。

| 指标 | R0 | R9 | 修复后 |
|---|---:|---:|---:|
| 普通 SysTick 中位数及 P95 | 47 | 48 | 47 |
| 每次投递路径 | 158 | 150 | 147 |
| 15000 次 SysTick 合计 | 705333 | 720306 | 705300 |
| 全程指令中位数 | 784298 | 798812 | 781492 |
| SVC 合计 | 3248 | 3224 | 3224 |
| UART 合计 | 480 | 483 | 486 |

固定窗口比 R9 少 15006 条（约 2.08%），比 R0 少 33 条。全程受输入时序影响，三次修复后样本分别为 780557、781733、781492 条。受代码布局影响，Monitor 的 UART 接收循环结束时多执行一次 0x1048 的无条件跳转，每次接收 161→162 条。本轮只测指令数，未测硬件中断响应延迟或真机周期。

## 内存与回归

Monitor 的以下数值均与 R9 相同，单位 B。

| Flash | 静态 RAM | 栈段 | 启动 MSP | 活动内核栈 | 用户栈 | 同时活动栈 |
|---:|---:|---:|---:|---:|---:|---:|
| 5697 | 72 | 1040 | 168 | 64 | 280 | 320 |

- [ARM 镜像及跟踪](../results/2026-12-19-tick/tick-arm.zip)覆盖四个角色各三次冷启动。其余三个镜像与 R9 的 SHA-256 逐一相同。Gateway 共 3000 个请求，Lifecycle 共 18 轮父子任务。
- [IA-32 镜像及日志](../results/2026-12-19-tick/tick-pc.zip)覆盖七个镜像、v86 应用和动态策略、全特性测试。临时工作目录的随机名称嵌入 .rodata，完整 ELF 散列不同。仅统一 target 下随机目录名后，各 PT_LOAD 的地址、标志、加载大小与内容一致。原始文件和加载大小均未增加。
- [逐次统计和反汇编](../results/2026-12-19-tick/summary.json)保留原始镜像散列、峰值及固定窗口。反汇编地址只适用于这次的 Monitor 镜像。
- [逐文件审计](../results/2026-12-19-tick/modules.csv)两组均为 4623 行，unsafe 关键字行 58、显式块覆盖 63 行、合并覆盖 103 行（2.228%）。注释移动了后续源码行号。历史结果单独核对。
- [默认主机测试](../results/2026-12-19-tick/default-tests.txt)通过 43 个集成测试和 1 个文档测试。全特性通过 45 个集成测试和 1 个文档测试。格式检查、主机全目标全特性和 ARM sensor 的 Clippy 均通过。

## 复核

在仓库根目录，沿用前轮的 Python、Rust、QEMU 和 v86 环境。离线回放使用已有归档。

```sh
python -B tools/checks/tick.py
python -B tools/unsafe_audit.py
python -B tools/unsafe_audit.py --checks
cargo fmt --check
cargo test --offline
cargo clippy --offline --all-features --all-targets -- -D warnings
cargo clippy --offline --release --target thumbv7m-none-eabi --example sensor -- -D warnings
```

重新采样在独立副本运行 python -B tools/checks/tick.py --run --write，覆盖本轮两个压缩包及汇总。历史 run.py 的 R9 已固定到 3abd38a，本轮通过 live 参数编译工作树。保留前轮工具链和工作路径长度以复核 IA-32 的嵌入路径。
