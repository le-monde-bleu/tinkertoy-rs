# Tinkertoy-RS

本分支从 main 的 ad77ef9 开始拆分 Cargo Workspace。请先读[分阶段计划](docs/architecture/PLAN.md)和[P1–P6 工程追踪](docs/architecture/TRACKING.md)。P2 的处理器代码见 [Cortex-M3](platforms/cortex_m3/mod.rs) 和 [IA-32](platforms/ia32/mod.rs)，设备接线见 [LM3S811](boards/lm3s811/mod.rs) 和 [PC](boards/pc/mod.rs)。旧实验按对应提交解释。

P6 固定 Monitor 输入，在 Cortex-M3 上对照协作事件、抢占事件和线程的 14 种构件组合。见[实验指南](docs/architecture/EXPERIMENTS.md)、[配置表](systems/matrix/profiles.toml)及[资源与指令统计](results/architecture-p6/matrix/resources.csv)。

P5 支持在 Monitor 和 Actuator 上选择下游事件模块。使用 `python tools/system_build.py monitor --compact` 构建两种架构，见[模块替换指南](docs/architecture/MODULES.md)和[资源对照](results/architecture-p5/compact/delta.csv)。

P4 可通过 `python tools/system_build.py monitor --arch arm` 单独构建 Monitor。见[系统组装指南](docs/architecture/SYSTEMS.md)和[P3 与 P4 资源对照](results/architecture-p4/delta.csv)。

P3 从[应用接口](api/src/lib.rs)开始。应用入口为 [Monitor](applications/monitor/src/lib.rs)、[Actuator](applications/actuator/src/lib.rs)、[Gateway](applications/gateway/src/lib.rs) 和 [Lifecycle](applications/lifecycle/src/lib.rs)。见[应用编写、绑定及独立测试](docs/architecture/APPLICATIONS.md)。

[路线 A 的研究问题与 R10–R19 工程方案](docs/route-a/研究相关工作综述.md) · [文献证据](docs/route-a/文献阅读索引.md) · [动机实验](docs/route-a/工程工作索引.md)

按 [Tinkertoy](https://github.com/0xTinkertoy) 的自动浇水案例，用 Rust 构建三套 Cortex-M3 裸机内核，在 QEMU 的 LM3S811EVB 上和固定版本的 C++ 原内核对照。内核库使用 no_std，不依赖第三方 Rust 包。板级代码包含汇编和 unsafe。项目用于复现实验，尚未在实物板验证。

**[最终验收与同配置资源对照](docs/ACCEPTANCE.md) · [控制器命令](docs/VALIDATION.md) · [复现追踪与研究点](TRACKING.md) · [执行路径与设计约束](docs/ARCHITECTURE.md) · [第三轮 ARM 测量摘要](results/2026-12-18-ia32/summary.json) · [原始样本](results/2026-12-18-ia32/rtt.csv)**

| 装配入口 | 执行模型 | 观察什么 |
|---|---|---|
| [Monitor](systems/monitor/arm.rs) | 共享栈、优先级抢占 | 低于 30% 后告警，直到高于 50% 才解除 |
| [Actuator](systems/actuator/arm.rs) | 共享栈、协作式先进先出 | 开关阀顺序、关阀确认、缺水告警 |
| [Gateway](systems/gateway/arm.rs) | 独立栈、三个翻译线程和一个空闲线程 | 32 字节请求、部分接收、唤醒和 HTTP 响应 |

## 第五轮动态栈水位

FreeRTOS 和 Zephyr 的六个应用镜像均已测量。见[逐线程结果](results/2026-12-18-water/stacks.csv)、[水位汇总](results/2026-12-18-water/summary.json)和[复测步骤](docs/PORTS.md)。运行 `python tools/water_report.py` 可直接从归档重算 36 次冷启动的结果。

## 第四轮移植

Monitor、Actuator 和 Gateway 现可在 IA-32/v86、FreeRTOS 和 Zephyr 上独立运行。后两套是依据论文重建的 Rust 对照应用。参见[构建和测试](docs/PORTS.md)、[九个镜像的测量摘要](results/2026-12-18-ports/summary.json)、[控制器和协议日志](results/2026-12-18-ports/run.log)以及[三组原始样本](results/2026-12-18-ports/rtt.csv)。运行 `python tools/verify_ports.py` 可离线检查记录。

## 当前电脑上运行

在 PowerShell 中进入项目。构建工具和依赖已经放在项目内。

```powershell
Set-Location ./tinkertoy-rs
cargo test
python tools/build.py
python tools/regression.py
python tools/board.py rust 1000
python tools/console.py --test
```

看到 dry、wet ack、empty 和成功退出，表示两台模拟板按预期交换了消息。Gateway 每次逐字节校验，任何不匹配都会中止。三个镜像在 target/rust 下。早期的 [单阈值示例](docs/PROTOTYPE.md) 仅供回归，运行 cargo run --example monitor 不会启动整板。

手工操作用 `python tools/console.py`。该命令启动三台模拟板与 [Rust 控制器](examples/controller.rs)，输入 `exit` 退出。动态线程和 IA-32 验证分别使用独立镜像。运行扩展测试前按 [验证手册](docs/VALIDATION.md) 准备 i686 目标与 Node.js。

## 标准对照流程

```powershell
python tools/reproduce.py --offline
```

使用已经导出的原版源码，重新编译功能版、原版求值配置和两种 Rust Gateway，执行测试、静态检查、伙伴分配器对象尺寸对照及模拟板实验。已构建全部镜像时可用 --built 跳过重新构建和主机测试。结果写入 target/results，已有的 results 归档不会被更新。若某次测试中止，请先查退出状态和日志，避免把上次结果当作本次的结果。

## 从新环境构建

本次环境为 Windows x64、PowerShell 7、Git、tar、Python 3.12、Rust 1.82.0 MSVC 和 Visual Studio 2022 C++ 生成工具。新环境有这些基础工具后执行以下命令。首次下载需要网络。脚本在 target 中展开 Windows 版 GCC 和 QEMU，默认使用本机回环地址及临时端口。

```powershell
rustup target add thumbv7m-none-eabi
rustup component add rustfmt clippy
python -m pip install --target .emu pyelftools==0.33 unicorn==2.1.4
./tools/bootstrap.ps1
python tools/reproduce.py
```

tools/reference.py 从公开仓库导出固定版本。target/upstream 是浅克隆缓存，**target/ref 才是 C++ 编译输入**。项目内工具链和原版检出都在 target，cargo clean 会同时移除它们。首次完整构建后可离线重跑。旧版 Unicorn 测试所需的依赖是可选的。

## 复核已归档结果

只需 Python 和 pyelftools 即可执行 `python tools/verify_archive.py 2026-12-18-ia32`。本轮核对栈布局、格式化输出、IA-32 日志、表 VI 差值和 36 个文件的哈希。无参数时复核 12 月 17 日的旧归档。归档 C++ 镜像沿用[原项目许可](results/2026-12-17/UPSTREAM-LICENSE.txt)。`python tools/lines.py` 从已导出的源码生成代码量清单，统计边界见追踪文档。

## 修改入口

- [服务 5](components/services/src/print.rs) 按上游 Print.h 的配置实现格式化输出。原版 Print.c 只用于对照，见[打印库许可](results/2026-12-18-ia32/PRINT-LICENSE.txt)。
- [IA-32 内核](ia32/kernel.rs) 与 [入口](platforms/ia32/boot.s) 使用共享调度器和格式化器。运行 `python tools/ia32.py` 验证时钟抢占、用户态返回、串口中断和[动态调度策略](docs/PORTS.md)。

- [kernel.rs](components/scheduler/src/kernel.rs) 和 [runtime.rs](components/execution/src/runtime.rs) 定义三套实际内核使用的队列、投递、阻塞和恢复逻辑。
- [task.rs](components/task/src/task.rs)、[scheduler.rs](components/scheduler/src/scheduler.rs) 和 [controller.rs](components/task/src/controller.rs) 提供可选的任务控制块、初始化、终结、多级调度以及短生命周期线程服务。
- [memory.rs](components/memory/src/memory.rs)、[overlay.rs](components/memory/src/overlay.rs) 和 [heap.rs](components/memory/src/heap.rs) 实现分配账本与对齐方式。
- [board.ld](board.ld)、[switch.s](platforms/cortex_m3/switch.s) 和 [板级代码](systems/common/arm/mod.rs) 定义异常向量、寄存器保存、串口及服务映射。
- [wire.rs](protocol/src/wire.rs) 是原控制器的协议子集。修改它后用 cargo test 和 cargo test --features fmt-http 检查两种输出方式。

