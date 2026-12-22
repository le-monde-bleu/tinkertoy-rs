# P5 下游模块替换指南

沿用 [P4 的系统工程](SYSTEMS.md)。Monitor 和 Actuator 可以直接选择两个事件实现。默认构建使用原有调度算法和注册表。compact 是独立的 [no_std 下游包](../../extensions/compact/Cargo.toml)，生产依赖只有 tt-interfaces 和 tt-memory。其余依赖用于和默认实现对照。

~~~powershell
python tools/system_build.py monitor --arch arm
python tools/system_build.py monitor --arch arm --compact
python tools/system_build.py actuator --arch ia32 --compact
cargo test --manifest-path extensions/compact/Cargo.toml --locked --offline
python tools/p5_negative.py
~~~

单独构建时同一角色、同一目标共用输出路径。需要同时留存两套镜像时按[工程追踪](TRACKING.md)中的顺序运行构建及归档脚本。

## 模块选择

先读 [Monitor 的类型选择](../../systems/monitor/main.rs)和 [Actuator 的类型选择](../../systems/actuator/main.rs)。两个系统使用相同的服务号、应用源码和串口协议。下表给出两套组合，其中 N 包含空闲槽。

| 接口 | 默认实现 | 下游实现 | 所有权及限制 |
|---|---|---|---|
| Scheduler&lt;N&gt; | Sensor 或 Valve | Scan&lt;Priority, true&gt; 或 Scan&lt;Arrival, false&gt; | 持有活动事件、父栈和等待顺序，拒绝投递不得发布新状态 |
| Table&lt;N&gt; | Registry | Slots | 管理槽号到回调入口的映射，0 保留给 idle |
| Controller&lt;N&gt; | Managed | Counted | 独占调度器与注册表，保护正在执行及排队的注册项 |
| Dispatcher&lt;N&gt; | Direct | Eager | 解析事件的立即入口与恢复入口，平台负责写栈帧 |
| StackPool&lt;SIZE&gt; | Heap 与 Constant&lt;8&gt; | Bitmap | 独占 ARM 启动栈区，返回不可复制的分配凭据，释放消耗凭据 |

[事件契约](../../interfaces/src/modules.rs) · [启动栈契约](../../components/memory/src/heap.rs) · [默认组合](../../components/execution/src/composition.rs) · [下游实现](../../extensions/compact/src/lib.rs)

### 只替换一个模块

在自己的系统清单中声明下游依赖，保留平台入口与应用绑定。在系统 main.rs 的相应配置中决定以下类型。例如保留默认控制器、注册表和派发器，单独换成扫描式调度器。

~~~rust
type Schedule = tt_compact::Scan<tt_compact::Priority, true>;
type Control = tt_execution::composition::Managed<Schedule, tt_event::events::Registry<4>>;
type Dispatch = tt_execution::composition::Direct;
~~~

改用 Slots&lt;4&gt; 即可单换注册表。要只换排序策略，可以固定 Scan 的第二个参数为 false，让 1、2、3 依次到达。第一个处理函数完成时，Arrival 选择 2，Priority 选择 3。在 Monitor 的生产配置中保持抢占，在 Actuator 的生产配置中保持协作。

[下游测试](../../extensions/compact/tests/conformance.rs)的 independent_swaps 演示如何在固定其他类型时分别替换四个事件模块。independent_queue_and_attributes 演示在线程模型中独立替换 Ready + Fits 就绪队列以及 Properties 任务属性，并检查阻塞、唤醒、终止和槽位复用。新增包时需把相应 Cargo 依赖和类型别名放在自己的系统工程，现有 --compact 开关只选择示例实现。

### 回调与栈的边界

- 事件控制器先确认槽已注册，再投递。排队事件只记编号。正在运行的回调被替换时，已创建的栈帧保持原入口，随后恢复的排队事件使用新入口。Counted 用一个位图缓存忙状态，最后一个重复事件离开才清除相应位。
- ARM 在 Mapper 返回后建立兄弟事件栈帧，避免覆盖仍被借用的帧。IA-32 继续使用静态栈。服务号解码、入口白名单、缓冲区校验和异常返回由平台及组装层保留。
- ARM 的固定栈区按任务编号递增，每块有 16 字节头部和 1024 字节栈。端口验证分配器返回的偏移与预期布局一致。Bitmap 最多支持 32 块，沿用相同头部预留以便对照。StackPool::initialize 在初始化器返回 None 时归还凭据。实际启动路径直接 reserve，启动栈在镜像运行期间常驻。
- 契约限制类型、容量和部分所有权。下游实现仍需遵守合法入口、调度顺序、父栈有效性和忙状态约定。Safe Rust 和测试不能证明任意第三方实现遵守这些约定。新增实现应先通过相同状态轨迹与平台验证。

本阶段验证共享栈事件控制器及事件派发、ARM 启动栈分配器的替换。Gateway 的常驻 Workers、Lifecycle 的动态线程控制器、通用动态堆和平台异常派发仍沿用各自路径。未提供运行中任意模块热替换。
