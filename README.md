# Tinkertoy-RS

## research/type-safe-composition · P1–P21

单核、`no_std`、静态资源的 Rust 内核构件组装框架。根目录的 [Cargo 工作区](Cargo.toml) 定义 16 个包。产品构建使用 Rust 类型、构件接线和 Cargo 特性，无需 Python 或旧 SDK。

|目录|职责|
|---|---|
|[foundation](foundation)|可信机器底座，启动、中断、上下文切换及链接|
|[modules](modules)|内核构件、能力接口与资源保护|
|[composition](composition)|静态组装、服务绑定与机器适配|
|[apps](apps)|八个应用的业务逻辑|
|[systems](systems)|系统接线、任务入口与镜像目标|

从 [Gateway 任务组装](systems/irrigation/src/threads.rs) 和 [启动入口](systems/irrigation/src/gateway.rs) 开始。其他配方见 [irrigation](systems/irrigation/src)、[sampler](systems/sampler/src)、[workloads](systems/workloads/src)、[mixed](systems/mixed/src) 和 [smoke](systems/smoke/src)。

```sh
cargo test --workspace --features tt-composition/machine --lib --tests --frozen
cargo build --release --frozen -p tt-irrigation --features boot,batch --bin gateway --target thumbv7m-none-eabi
cargo build --release --frozen -p tt-irrigation --features boot,batch --bin gateway --target i686-unknown-linux-gnu
```

构建前安装相应 Rust 目标。去掉 `batch` 可构建逐字传输版。[P20 验收](experiments/p20/README.md) · [P21 组装与替换](experiments/p21/README.md) · [当前追踪](docs/type-safe-composition/TRACKING.md) · [安全不变量](docs/type-safe-composition/INVARIANTS.md)

## 实验与历史版本

[experiments](experiments) 保存实验驱动、夹具、记录和以下辅助文件。它们不参与产品构建。

|目录|用途|
|---|---|
|[experiments/tools](experiments/tools)|栈跟踪与重放、资源统计、C++ 和 RTOS 对照工具|
|[experiments/platforms/ia32](experiments/platforms/ia32)|v86 模拟器与串口桥接。机器底座仍位于 foundation|
|[experiments/rtos](experiments/rtos)|FreeRTOS、Zephyr 对照移植输入，由 [compare/build.py](experiments/compare/build.py) 复制到临时构建目录并适配|
|[experiments/host/contract-check](experiments/host/contract-check)|历史契约证据表与审查记录，不含旧检查器|

从仓库根目录执行以下命令可离线复核冻结数据。P21 审计会重新生成其 summary.json。完整构建和模拟器运行所需依赖见各阶段说明。

```sh
python -B experiments/compare/verify.py
python -B experiments/final/verify.py
python -B experiments/p21/audit.py
```

IA-32 辅助脚本优先读取本地 `target/ia32` 的 v86 和 BIOS，未安装 v86 时使用同级工作树的 `../tinkertoy-rs-open/target/ia32`。传入 ELF 路径可直接运行指定镜像。共享工具链与历史测试输出不属于 Cargo 编译缓存。旧版报告和原始数据仍在 `docs/`、`results/`，根目录 TRACKING.md 为历史记录。

历史命令依赖当时的目录布局。复现旧系列时检出 [N30](https://github.com/le-monde-bleu/tinkertoy-rs/tree/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92)，复现清理前的工作区或带整树一致性校验的 P20 实验时检出 [P20](https://github.com/le-monde-bleu/tinkertoy-rs/tree/f1be14709116444ac8f24f76ce633310a8a3ddab)。其他阶段按各阶段报告的固定提交复验。

## 第一阶段索引

P10.11 保留 `tt_startup::install!(crate::Driver)`。宏只做安全类型绑定，启动和异常 ABI、状态及栈存储均在底座中生成。见[展开检查、crate 级 TCB 和 LCS 对照](experiments/p1011/README.md)。

P10.10 任务服务通过 `Lifecycle<T>` 接入控制器，调用客户端通过 `Catalog<H>` 获取编译期服务号集合。见[依赖检查、替换与双平台对照](experiments/p1010/README.md)。

P10.9 三个应用均可单独复制和构建。新应用自行定义业务入口及所需端口，由系统配方连接具体实现。无需注册应用或修改[灌溉协议](systems/irrigation/src/protocol.rs)。见[仓库外验证](experiments/p109/README.md)。

[工程方案](docs/type-safe-composition/P1-P20.md) · [开发追踪与复核](docs/type-safe-composition/TRACKING.md) · [安全不变量](docs/type-safe-composition/INVARIANTS.md)

P10.7 将 [Dispatcher](modules/src/dispatcher.rs)、[系统调用客户端](modules/src/syscall.rs) 和[类型化例程适配器](modules/src/services/typed.rs) 归入 `tt-modules`。[组装库](composition/src/lib.rs) 负责声明宏和名称导出。可选用 [P7 手写配方](systems/smoke/src/p7.rs) 或 [P10.6 类型化配方](experiments/p106/typed.rs)。[十类 Module 核对和双端验证](experiments/p107/README.md)。

P9 增加 [Monitor](apps/monitor/src/lib.rs)、[Actuator](apps/actuator/src/lib.rs)、[Gateway](apps/gateway/src/lib.rs) 和[灌溉系统配方](systems/irrigation/src)。[同功能核对与重放](experiments/p9/README.md)。

P3 的根工作区包含可信机器底座 `tt-startup`、功能库 `tt-modules`、组装库 `tt-composition` 和单任务系统 `tt-smoke`。参见[独立下游模板](experiments/p3/downstream/Cargo.toml)、[服务绑定](experiments/p3/downstream/src/lib.rs)、[仓库外验证](experiments/p3/external.json)和[两端启动回执](experiments/p3/smoke.json)。

P4 新增[任务记录与控制器](modules/src/task/mod.rs)、[同一脚本下的三种记录](experiments/p4/records.rs)和[目标布局回执](experiments/p4/results.json)。启动系统仍沿用 P3。

P5 新增[调度器与就绪队列](modules/src/scheduler/mod.rs)、[类型化事件路由](modules/src/scheduler/assembly.rs)和[下游替换示例](experiments/p5/client.rs)。

P6 新增[有界分配器](modules/src/memory/mod.rs)、[切片内空闲链表](modules/src/memory/heap.rs)与[同一控制器下的分配器替换](modules/tests/allocator.rs)。

P7 新增[分派器](modules/src/dispatcher.rs)、[等待与唤醒例程](modules/src/services/notification.rs)、[双任务系统](systems/smoke/src/p7.rs)和[计时系统](systems/smoke/src/clock.rs)。

P8 新增[执行模型](modules/src/execution.rs)、[九任务线程配方](systems/smoke/src/threads.rs)和[嵌套事件配方](systems/smoke/src/events.rs)，共用同一采样转换函数。
