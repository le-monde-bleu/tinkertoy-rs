# Tinkertoy-RS

## research/type-safe-composition · P10.11

P10.11 保留 `tt_startup::install!(crate::Driver)`。宏只做安全类型绑定，启动和异常 ABI、状态及栈存储均在底座中生成。见[展开检查、crate 级 TCB 和 LCS 对照](experiments/p1011/README.md)。

P10.10 任务服务通过 `Lifecycle<T>` 接入控制器，调用客户端通过 `Catalog<H>` 获取编译期服务号集合。见[依赖检查、替换与双平台对照](experiments/p1010/README.md)。

P10.9 三个应用均可单独复制和构建。新应用自行定义业务入口及所需端口，由系统配方连接具体实现。无需注册应用或修改[灌溉协议](systems/irrigation/src/protocol.rs)。见[仓库外验证](experiments/p109/README.md)。

[工程方案](docs/type-safe-composition/P1-P20.md) · [开发追踪与复核](docs/type-safe-composition/TRACKING.md) · [安全不变量](docs/type-safe-composition/INVARIANTS.md)

P10.7 将 [Dispatcher](modules/src/dispatcher.rs)、[系统调用客户端](modules/src/syscall.rs) 和[类型化例程适配器](modules/src/services/typed.rs) 归入 `tt-modules`。[组装库](composition/src/lib.rs) 负责声明宏和名称导出。可选用 [P7 手写配方](systems/smoke/src/p7.rs) 或 [P10.6 类型化配方](experiments/p106/typed.rs)。[十类 Module 核对和双端验证](experiments/p107/README.md)。

P9 增加 [Monitor](apps/monitor/src/lib.rs)、[Actuator](apps/actuator/src/lib.rs)、[Gateway](apps/gateway/src/lib.rs) 和[灌溉系统配方](systems/irrigation/src)。[同功能核对与重放](experiments/p9/README.md)。

当前工作区还包含三个应用和 `tt-irrigation`。应用目录下的 `system.toml` 只服务于历史工具，当前配方不读取。

P3 的根工作区包含可信机器底座 `tt-startup`、功能库 `tt-modules`、组装库 `tt-composition` 和单任务系统 `tt-smoke`。参见[独立下游模板](experiments/p3/downstream/Cargo.toml)、[服务绑定](experiments/p3/downstream/src/lib.rs)、[仓库外验证](experiments/p3/external.json)和[两端启动回执](experiments/p3/smoke.json)。

P4 新增[任务记录与控制器](modules/src/task/mod.rs)、[同一脚本下的三种记录](experiments/p4/records.rs)和[目标布局回执](experiments/p4/results.json)。启动系统仍沿用 P3。

P5 新增[调度器与就绪队列](modules/src/scheduler/mod.rs)、[类型化事件路由](modules/src/scheduler/assembly.rs)和[下游替换示例](experiments/p5/client.rs)。

P6 新增[有界分配器](modules/src/memory/mod.rs)、[切片内空闲链表](modules/src/memory/heap.rs)与[同一控制器下的分配器替换](modules/tests/allocator.rs)。

P7 新增[分派器](modules/src/dispatcher.rs)、[等待与唤醒例程](modules/src/services/notification.rs)、[双任务系统](systems/smoke/src/p7.rs)和[计时系统](systems/smoke/src/clock.rs)。

P8 新增[执行模型](modules/src/execution.rs)、[九任务线程配方](systems/smoke/src/threads.rs)和[嵌套事件配方](systems/smoke/src/events.rs)，共用同一采样转换函数。

下文为历史资料，复现旧工程请在独立工作树检出 [N30](https://github.com/le-monde-bleu/tinkertoy-rs/tree/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92) 后执行。

## research/open-assembly · N30 跨 Module 资源保护

[选型、构建和排错](docs/open-assembly/RESOURCE-GUIDE.md) · [验收报告](docs/open-assembly/N30.md) · [复核与重建](tools/n30/README.md) · [安全不变量](docs/open-assembly/INVARIANTS.md)

默认组装沿用 N22。历史阶段的复核脚本须在对应源码版本上运行。当前归档复核用 `python -B tools/n30/check.py`。

## research/open-assembly · N22 模块级按需裁剪与验证

[模块检查和资源对照](docs/open-assembly/N22.md) · [实验复核](tools/n22/README.md) · [不变量](docs/open-assembly/INVARIANTS.md#n22-模块级按需裁剪与验证) · [镜像证据](results/open-assembly/n22/audit.json)

应用构建入口沿用 N21。只读核验执行 `python -B tools/n22/check.py`。Python 与语法探针仅用于实验。

## research/open-assembly · N21 统一机器底座与开放组装入口

[当前架构及八个应用](docs/open-assembly/N21.md) · [公共入口](systems/common/node.rs) · [Edge 组装](examples/n15/edge/system.rs) · [复核与重测](tools/n21/README.md) · [安全不变量](docs/open-assembly/INVARIANTS.md#n21-统一机器底座与开放组装入口)

在 examples/n15/edge 下执行 `cargo build --release --frozen --target thumbv7m-none-eabi`。IA-32 目标为 i686-unknown-linux-gnu。下方各阶段说明对应历史版本，原系统包和平台专用入口已移除，请在相应提交复现旧命令。

## research/open-assembly · N20 独立轻量级可信底座

[依赖与测试](docs/open-assembly/N20.md) · [策略接口](assembly/src/lib.rs) · [独立镜像](examples/n20/src/main.rs) · [复现说明](tools/n20/README.md) · [安全不变量](docs/open-assembly/INVARIANTS.md#n20-独立轻量级可信底座)

## research/open-assembly · N19 通用分派优化

[Flash 归因与复现](docs/open-assembly/N19.md) · [查找差分测试](examples/n19/routes.rs) · [逐配置对照](results/open-assembly/n19/station-comparison.json) · [安全不变量](docs/open-assembly/INVARIANTS.md#n19-通用分派优化)

## research/open-assembly · N18 静态任务容量泛型化

[设计、实验与复现](docs/open-assembly/N18.md) · [自定义任务数量与权限](examples/n18/station/application/src/lib.rs) · [九任务时钟抢占](examples/n18/timed.rs) · [安全不变量](docs/open-assembly/INVARIANTS.md#n18-静态任务容量)

tt_dispatch 按静态任务表长度生成就绪集合、栈区和帧表。任务数量受目标资源约束。N17 的八任务限制仅适用于当时的实现。

## research/open-assembly · N17 静态多任务组装

[1–8 任务组装与实验](docs/open-assembly/N17.md) · [自定义入口、栈和调度](examples/n17/station/application/src/lib.rs) · [时钟分派](examples/n17/timed.rs) · [安全边界](docs/open-assembly/INVARIANTS.md#n17-静态多任务)

## research/open-assembly · N16 开放组装验收

[从独立应用开始](docs/open-assembly/N15.md) · [开发包](tools/n15/export.ps1) · [站点应用](examples/n15/downstream/application/src/lib.rs) · [双平台验收与限制](docs/open-assembly/N16.md) · [安全不变量](docs/open-assembly/INVARIANTS.md)

新应用在本地定义服务、任务与资源连接，无需注册业务名。八个原有示例沿用兼容适配。镜像组装和构建使用 Rust 与 Cargo。归档只读复核运行 `python -B tools/n16/verify.py`。

## research/open-assembly · N14 按连接审核与自动裁剪

[使用与复核](docs/open-assembly/N14.md) · [下游工程](examples/n14/level/Cargo.toml) · [审核与类型绑定](host/contract-check/open.rs) · [同功能开销](results/open-assembly/n14/sizes.csv) · [安全边界](docs/open-assembly/INVARIANTS.md)

默认保留完整保护。auto 只对审核通过的固定就绪队列连接省略影子账本。未命中时恢复检查，手写省略缺少证据时拒绝构建。

## research/open-assembly · N13 跨构件资源契约

[保护机制与复现](docs/open-assembly/N13.md) · [资源所有者](components/protection/src/lib.rs) · [下游应用](examples/n13/level/application/src/lib.rs) · [20 项契约](results/open-assembly/n13/contract-map.csv) · [开销](results/open-assembly/n13/sizes.csv)

## research/open-assembly · N12 按需裁剪

[优化与实测](docs/open-assembly/N12-OPT.md) · [服务与调度接口](components/dispatch/src/lib.rs) · [下游水位应用](examples/n12/level/application/src/lib.rs) · [机器切换与实验](docs/open-assembly/N12.md) · [安全不变量](docs/open-assembly/INVARIANTS.md)

在 examples/n12/level 运行 `cargo build --release --frozen --target thumbv7m-none-eabi --features clock,stats`。目标也可用 i686-unknown-linux-gnu。省略 features 使用单事件处理，threads、coop、clock 分别选择固定任务唤醒抢占、协作让出和定时切换。要保留 N12 通用逻辑创建及调度流程，请显式加上 lifecycle，例如 `--features lifecycle,clock,stats`。两种模式均使用永久物理栈。

## research/open-assembly · N11

[公共构造器](components/composition/src/lib.rs) · [下游调度示例](examples/n11/relay/application/src/lib.rs) · [N11 接入与实验](docs/open-assembly/N11.md)

在 examples/n11/relay 目录运行 `cargo build --release --frozen --target thumbv7m-none-eabi --features priority,array`，或改用 i686-unknown-linux-gnu。示例用真实定时事件驱动逻辑调度，机器上下文仍归 N10 端口控制。

## research/open-assembly · N10

[开放启动示例](examples/n10/water/application/src/lib.rs) · [接入、回归与资源对照](docs/open-assembly/N10.md) · [追踪](docs/open-assembly/TRACKING.md) · [安全不变量](docs/open-assembly/INVARIANTS.md)

在 examples/n10/water 目录执行 `cargo build --release --frozen --target thumbv7m-none-eabi` 或 `cargo build --release --frozen --target i686-unknown-linux-gnu`。构建无需 Python，外部应用通过 tt-startup 提供 System。下文保留历史兼容入口。

## research/native-assembly · Cargo 原生组装

[八角色与外部接入](docs/native/DEVELOPER.md) · [最终验收](docs/native/N8.md) · [开发追踪](docs/native/TRACKING.md) · [安全不变量](docs/native/INVARIANTS.md)

安装 Rust 1.82.0 与相应目标库。从系统包目录构建，加载该包的板级配置。系统组装和链接无需 Python。

```powershell
Push-Location systems/edge
cargo build --release --frozen --target thumbv7m-none-eabi
cargo build --release --frozen --target i686-unknown-linux-gnu
Pop-Location
```

需要按证据裁剪时使用 systems/checked-* 并遵守配对授权。历史 SDK、模拟器驱动和统计脚本用于复核。

## 历史路线与对照工具

[R21 项目架构与验收](docs/route-a/ARCHITECTURE.md) · [六类应用](apps/) · [R21 构件模型与 TOML](docs/route-a/R21.md) · [独立构件库](components/) · [历史 TOML 配置入口](sdk/catalog.py) · [平台适配](platforms/)

在仓库根目录用 `python sdk/compose.py catalog` 查看可选构件，用 `python sdk/compose.py plan apps/pipeline --platform ia32` 查看组装结果。目标可选 arm、ia32，默认 arm。

[从独立应用包构建内核](docs/route-a/DEVELOPER.md) · [应用示例](apps/) · [R17 独立开发验收](docs/route-a/R17.md)

[路线 A 的研究问题与 R10–R19 工程方案](docs/route-a/研究相关工作综述.md) · [文献证据](docs/route-a/文献阅读索引.md) · [动机实验](docs/route-a/工程工作索引.md)

按 [Tinkertoy](https://github.com/0xTinkertoy) 的自动浇水案例，用 Rust 构建三套 Cortex-M3 裸机内核，在 QEMU 的 LM3S811EVB 上和固定版本的 C++ 原内核对照。内核库使用 no_std，不依赖第三方 Rust 包。板级代码包含汇编和 unsafe。项目用于复现实验，尚未在实物板验证。

**[最终验收与同配置资源对照](docs/ACCEPTANCE.md) · [控制器命令](docs/VALIDATION.md) · [复现追踪与研究点](TRACKING.md) · [执行路径与设计约束](docs/ARCHITECTURE.md) · [第三轮 ARM 测量摘要](results/2026-12-18-ia32/summary.json) · [原始样本](results/2026-12-18-ia32/rtt.csv)**

| 装配入口 | 执行模型 | 观察什么 |
|---|---|---|
| [Monitor](platforms/arm/sensor.rs) | 共享栈、优先级抢占 | 低于 30% 后告警，直到高于 50% 才解除 |
| [Actuator](platforms/arm/actuator.rs) | 共享栈、协作式先进先出 | 开关阀顺序、关阀确认、缺水告警 |
| [Gateway](platforms/arm/gateway.rs) | 独立栈、三个翻译线程和一个空闲线程 | 32 字节请求、部分接收、唤醒和 HTTP 响应 |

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

手工操作用 `python tools/console.py`。该命令启动三台模拟板与 [Rust 控制器](platforms/arm/controller.rs)，输入 `exit` 退出。动态线程和 IA-32 验证分别使用独立镜像。运行扩展测试前按 [验证手册](docs/VALIDATION.md) 准备 i686 目标与 Node.js。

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

- [服务 5](src/services/print.rs) 按上游 Print.h 的配置实现格式化输出。原版 Print.c 只用于对照，见[打印库许可](results/2026-12-18-ia32/PRINT-LICENSE.txt)。
- [IA-32 内核](platforms/ia32/kernel.rs) 与 [入口](platforms/ia32/boot.s) 使用共享调度器和格式化器。运行 `python tools/ia32.py` 验证时钟抢占、用户态返回、串口中断和[动态调度策略](docs/PORTS.md)。

- [kernel.rs](src/system/kernel.rs) 和 [runtime.rs](src/system/runtime.rs) 定义三套实际内核使用的队列、投递、阻塞和恢复逻辑。
- [task.rs](src/tasks/task.rs)、[scheduler.rs](src/scheduling/scheduler.rs) 和 [controller.rs](src/tasks/controller.rs) 提供可选的任务控制块、初始化、终结、多级调度以及短生命周期线程服务。
- [memory.rs](src/storage/memory.rs)、[overlay.rs](src/storage/overlay.rs) 和 [heap.rs](src/storage/heap.rs) 实现分配账本与对齐方式。
- [board.ld](board.ld)、[switch.s](platforms/arm/board/switch.s) 和 [板级代码](platforms/arm/board/mod.rs) 定义异常向量、寄存器保存、串口及服务映射。
- [wire.rs](src/services/wire.rs) 是原控制器的协议子集。修改它后用 cargo test 和 cargo test --features fmt-http 检查两种输出方式。

