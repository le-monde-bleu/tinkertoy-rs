# Tinkertoy-RS

## research/type-safe-composition · P1–P25

[P25 正式版四系统综合对照](experiments/p25-eval/README.md) · [离线交互图表](experiments/p25-eval/results/index.html) · [组装工作量](experiments/p25-eval/results/assembly.csv)

[P25 断言审查与 Edge 镜像归因](experiments/p25/README.md) 说明默认 `boot` 和 `boot,acceptance` 的差异、接口变化及两平台验证结果。

[P24 八个应用的职责划分与两平台验证](experiments/p24/README.md) 记录应用独立编译、系统接线和组装成本。应用入口位于 apps/，机器启动与接线位于 systems/。

[P23 通用请求、分派与事件服务](experiments/p23/README.md) 提供三节点的构造成本、两平台资源和替换记录。[请求控制器](modules/src/services/requests.rs) 通过 [Gateway 配方](systems/gateway/src/lib.rs) 选择，原来的 `Readers::default()` 改用 `tt_gateway::readers()`。

单核、`no_std`、静态资源的 Rust 内核构件组装框架。根目录的 [Cargo 工作区](Cargo.toml) 定义 23 个包。产品构建使用 Rust 类型、构件接线和 Cargo 特性，无需 Python 或旧 SDK。

|目录|职责|
|---|---|
|[foundation](foundation)|可信机器底座，启动、中断、上下文切换及链接|
|[modules](modules)|内核构件、能力接口与资源保护|
|[composition](composition)|静态组装、服务绑定与机器适配|
|[apps](apps)|八个应用的业务逻辑|
|[systems](systems)|系统接线、任务入口与镜像目标|

## 从系统入口开始

八个应用各有一个 Cargo 系统工程。打开 `systems/<应用>/src/main.rs` 查看静态组装入口，`tt_startup::install!` 绑定到可信底座。上电后 `Startup::boot` 构造状态，`Startup::main` 进入运行流程。无需运行时注册表或脚本生成内核。

|系统入口|主要选择|
|---|---|
|[Monitor](systems/monitor/src/main.rs)、[Actuator](systems/actuator/src/main.rs)|各自选择事件注册表、嵌套深度、服务及定时配置|
|[Gateway](systems/gateway/src/main.rs)|批量或逐字接收、服务路由、工作任务。[同包调度配方](systems/gateway/src/lib.rs) 选择调度器、就绪队列和接收等待队列|
|[Sampler](systems/sampler/src/main.rs)|设备端口、保护模式、通道容量和任务栈|
|[Pipeline](systems/pipeline/src/main.rs)|作业队列与应用处理函数|
|[Lifecycle](systems/lifecycle/src/main.rs)|就绪队列、候选选择和回收流程|
|[Thermal](systems/thermal/src/main.rs)、[Edge](systems/edge/src/main.rs)|各自装配告警注册表。Edge 另选采样通道、保护方式及处理阶段|

`systems/shared/` 存放协议库、处理阶段库和按需引入的事件适配源码。Edge 使用 Sampler 和 Thermal 的业务库，无需这两个系统工程。[Mixed](systems/mixed/src/main.rs) 和 [Smoke](systems/smoke/src/main.rs) 是额外的验证工程。

```sh
cargo test --workspace --features tt-composition/machine --lib --tests --frozen
cargo build --release --frozen --manifest-path systems/gateway/Cargo.toml --features boot,batch --target thumbv7m-none-eabi
cargo build --release --frozen -p tt-gateway --features boot,batch --target i686-unknown-linux-gnu
```

构建前安装相应 Rust 目标。Gateway 用 `boot,batch` 在回调期间只读借用已发布的帧，解析结束归还槽位。改用 `boot,batch-copy` 可先复制并归还槽位，再独立处理。只用 `boot` 为逐字传输，无需缓冲池。[交付方式对照](experiments/p22-delivery/README.md)。其他应用使用 `-p tt-<应用名> --features boot`。[P22 独立工程验收](experiments/p22/README.md) · [四系统对照评估](experiments/p22-eval/README.md) · [离线交互图表](experiments/p22-eval/results/index.html) · [当前追踪](docs/type-safe-composition/TRACKING.md) · [安全不变量](docs/type-safe-composition/INVARIANTS.md)

## 实验与历史版本

[experiments](experiments) 保存实验驱动、夹具、记录和以下辅助文件。它们不参与产品构建。

|目录|用途|
|---|---|
|[experiments/tools](experiments/tools)|栈跟踪与重放、资源统计、C++ 和 RTOS 对照工具|
|[experiments/platforms/ia32](experiments/platforms/ia32)|v86 模拟器与串口桥接。机器底座仍位于 foundation|
|[experiments/rtos](experiments/rtos)|FreeRTOS、Zephyr 对照移植输入，由 [compare/build.py](experiments/compare/build.py) 复制到临时构建目录并适配|
|[experiments/host/contract-check](experiments/host/contract-check)|历史契约证据表与审查记录，不含旧检查器|

从仓库根目录执行以下命令可离线复核冻结数据。P22 的 audit.py 依赖当时的源码布局，请在 c6d4740e 上运行。完整构建和模拟器运行所需依赖见各阶段说明。

```sh
python -B experiments/compare/verify.py
python -B experiments/final/verify.py
python -B experiments/p23/verify.py
```

IA-32 辅助脚本优先读取本地 `target/ia32` 的 v86 和 BIOS，未安装 v86 时使用同级工作树的 `../tinkertoy-rs-open/target/ia32`。传入 ELF 路径可直接运行指定镜像。共享工具链与历史测试输出不属于 Cargo 编译缓存。旧版报告和原始数据仍在 `docs/`、`results/`，根目录 TRACKING.md 为历史记录。

历史命令依赖当时的目录布局。复现旧系列时检出 [N30](https://github.com/le-monde-bleu/tinkertoy-rs/tree/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92)，复现清理前的工作区或带整树一致性校验的 P20 实验时检出 [P20](https://github.com/le-monde-bleu/tinkertoy-rs/tree/f1be14709116444ac8f24f76ce633310a8a3ddab)。复验原有三工程布局及 P21 脚本请检出 [85fa0f2d](https://github.com/le-monde-bleu/tinkertoy-rs/tree/85fa0f2ddc40becaf8ee5945a754085703c2854b)。其他阶段按各阶段报告的固定提交复验。

## 第一阶段索引

P10.11 保留 `tt_startup::install!(crate::Driver)`。宏只做安全类型绑定，启动和异常 ABI、状态及栈存储均在底座中生成。见[展开检查、crate 级 TCB 和 LCS 对照](experiments/p1011/README.md)。

P10.10 任务服务通过 `Lifecycle<T>` 接入控制器，调用客户端通过 `Catalog<H>` 获取编译期服务号集合。见[依赖检查、替换与双平台对照](experiments/p1010/README.md)。

P10.9 三个应用均可单独复制和构建。新应用自行定义业务入口及所需端口，由系统配方连接具体实现。无需注册应用或修改[灌溉协议](systems/shared/wire/src/lib.rs)。见[仓库外验证](experiments/p109/README.md)。

[工程方案](docs/type-safe-composition/P1-P20.md) · [开发追踪与复核](docs/type-safe-composition/TRACKING.md) · [安全不变量](docs/type-safe-composition/INVARIANTS.md)

P10.7 将 [Dispatcher](modules/src/dispatcher.rs)、[系统调用客户端](modules/src/syscall.rs) 和[类型化例程适配器](modules/src/services/typed.rs) 归入 `tt-modules`。[组装库](composition/src/lib.rs) 负责声明宏和名称导出。可选用 [P7 手写配方](systems/smoke/src/p7.rs) 或 [P10.6 类型化配方](experiments/p106/typed.rs)。[十类 Module 核对和双端验证](experiments/p107/README.md)。

P9 增加 [Monitor](apps/monitor/src/lib.rs)、[Actuator](apps/actuator/src/lib.rs)、[Gateway](apps/gateway/src/lib.rs) 和[灌溉系统配方](systems/monitor/src/main.rs)。[同功能核对与重放](experiments/p9/README.md)。

P3 的根工作区包含可信机器底座 `tt-startup`、功能库 `tt-modules`、组装库 `tt-composition` 和单任务系统 `tt-smoke`。参见[独立下游模板](experiments/p3/downstream/Cargo.toml)、[服务绑定](experiments/p3/downstream/src/lib.rs)、[仓库外验证](experiments/p3/external.json)和[两端启动回执](experiments/p3/smoke.json)。

P4 新增[任务记录与控制器](modules/src/task/mod.rs)、[同一脚本下的三种记录](experiments/p4/records.rs)和[目标布局回执](experiments/p4/results.json)。启动系统仍沿用 P3。

P5 新增[调度器与就绪队列](modules/src/scheduler/mod.rs)、[类型化事件路由](modules/src/scheduler/assembly.rs)和[下游替换示例](experiments/p5/client.rs)。

P6 新增[有界分配器](modules/src/memory/mod.rs)、[切片内空闲链表](modules/src/memory/heap.rs)与[同一控制器下的分配器替换](modules/tests/allocator.rs)。

P7 新增[分派器](modules/src/dispatcher.rs)、[等待与唤醒例程](modules/src/services/notification.rs)、[双任务系统](systems/smoke/src/p7.rs)和[计时系统](systems/smoke/src/clock.rs)。

P8 新增[执行模型](modules/src/execution.rs)、[九任务线程配方](systems/smoke/src/threads.rs)和[嵌套事件配方](systems/smoke/src/events.rs)，共用同一采样转换函数。
