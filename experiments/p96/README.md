# P9.6　静态组装约束审计与验证

以 [P9.5](https://github.com/le-monde-bleu/tinkertoy-rs/commit/497a31d0aebfdb0cbd1c8d1ead7d30b7ff2a2178) 为起点。目标是同一条约束只维护一次，分清 Rust 能检查的关系和人工仍需论证的行为。以下记录只用于复核，不是组装输入。

## 十类 Module 逐项核对

|Module|显式声明或选择|编译器检查及事实来源|仍需运行时或外部保证|
|---|---|---|---|
|01 Constraints|消费端要求能力，提供者实现 trait|[任务](../../modules/src/task/mod.rs)的 Priority、Compatible 与[事件](../../modules/src/scheduler/assembly.rs)的 Handle 分别表达可用操作|实现是否遵守语义，未实例化泛型及自定义旁路|
|02 Scheduler|调度策略、级数、存储、任务容量|Multi 对队列要求 Fits，Rank 限定级数。通知配方 SLOTS 贯穿机器、调度和创建，Pair 要求 Schedule<2,1,true>|外部 Fits 是承诺。就绪队列唯一性、实际顺序和动态级别继续检查。允许按 FIFO 放置同时保留用于直接比较的等级|
|03 Memory Allocator|账本、对齐、池步长、字数和块数|[Pool::new](../../modules/src/memory/mod.rs) 可用 const 初始化。检查步长、容量乘法、位图，Constant 的零倍数在使用时拒编|普通调用的 count 仍在构造时检查，运行时请求过大或耗尽返回 None。未加入全局堆|
|04 Context Switcher|静态栈和工作入口|[安装入口](../../foundation/common/port.rs)按 Config 数组取槽数，多槽要求非返回的 C ABI 安全函数。启用父帧需要单槽|工作函数内容、休眠槽静止事实及恢复目标的窗口复核|
|05 Execution State|每槽预算与平台|[Layout](../../foundation/common/lib.rs)核对非空、尺寸、对齐和总长。底座持有真实 SP|栈峰值、设备进入时的现场、物理容量及链接布局|
|06 System Call|操作编号与需要的客户端能力|[事件调用端](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/event_port.rs)与服务端共享 Op。类型化表客户端实例化调用时检查服务存在|标量输入、机器保留操作、调用来源和业务参数|
|07 Dispatcher|系统选择直接匹配或服务表|[service_ids!](../../composition/src/lib.rs)生成键与解码，重复编号、保留号或无兜底时漏列枚举成员拒编。构造 Client 时求值服务表|若下游使用通配分支，不能保证每个键有可用实现。选择自定义 Mapper 仍需核验|
|08 Kernel Service Routines|例程的状态类型与所需动作|[Pair](../../modules/src/services/notification.rs)分别只要求 Block 或 Wake，外部缺 Wake 拒编|标签、当前槽、权限和失败时保持原值|
|09 Execution Models|线程表、事件模式、深度、IRQ 需求|三处 Events 直接使用 Driver::DEPTH，Gateway 从 READERS 派生工作区及机器槽数。九线程从同一 TASKS 定义入口和栈|任意配方若另写一份无联系的深度、设备开关或表，编译器不会自行发现语义冲突|
|10 Task Control Block|任务栈类型、属性、回复能力|[Compatible、Status](../../modules/src/task/mod.rs) 与 [Retirable](../../modules/src/task/controller.rs)限制可执行操作。沿用 [P4 证据](../../docs/type-safe-composition/TRACKING.md)，本轮重跑主机任务测试|属性值范围、合法状态转移、最后访问和回收次序|

## 验证

- [编译记录](probes.json)由 [check.py](check.py) 在临时目录编译 rlib。旧源从固定 Git 提交提取，新源从工作区读取，均使用 rustc 1.82.0。没有执行非法镜像。ARM 24 例，5 个合法配置通过，19 个负例逐项匹配错误码和诊断。IA-32 复核其中 6 例，2 个通过、4 个拒绝。按唯一案例计数，不累加平台。缺入口、延迟缺入口、多槽父帧、未调用的重复表及零对齐这五例在旧版均能编译。另直接修改内存中的 P7 槽数与 Gateway 读者数，验证实际连接，正例由两端镜像覆盖。
- [仓库外](external.json)复用 P3、P7 夹具，两个提供者分别返回 4660、4667，客户端摘要保持不变。两端生成 ELF，8 个负例匹配诊断。与前述编译探针有重叠，未合并计数。本项仅构建外部镜像，P10 再做完整独立验收。
- [测试名单](tests.json)含 33 项宿主测试、17 项定向 Miri，分别覆盖底座纯逻辑 5、分派 5、内存 7。Miri 无法运行机器汇编。
- [启动](p2.json)、[通知和时钟](p7.json)、[线程和事件](p8.json)、[三个应用](p9.json)与 P9.5 的 18 条轨迹一致。P9 沿用历史脚本标签 p9，只运行当前代码，按原规则归一化问候基址并核对分片输入。16 个测量镜像的 SHA-256 与运行回执一致。P2 另运行普通版。无新增生产依赖。

## 规模与开销

[基线](../p95/after.json)与[最终结果](after.json)沿用 [P9.5 口径](../p95/README.md)。同特性、优化选项及目标，smoke 用 probe，灌溉应用用 boot。控制流代理是关键词及运算符文本计数，含 const 分支和宏，不等于运行时分支数或圈复杂度。

|范围|Rust 有效行|控制流代理|公开 trait|unsafe 词数|
|---|---|---|---|---|
|底座，已计入框架|751 → 760|106 → 112|3 → 3|47 → 47|
|框架|2586 → 2614|311 → 320|32 → 32|47 → 47|
|两个系统工程|909 → 931|131 → 140|0 → 0|0 → 0|
|框架及系统|3495 → 3545|442 → 460|32 → 32|47 → 47|

单位 B。镜像统计有分配标志且非 NOBITS 的节，可写统计有分配和写标志的节。包含静态任务栈，ARM 的 MSP 另保留 2048 B。未测活动栈和时延。中间版是工作入口尚经转发的调试观测，未单独冻结；仅基线与最终版作为正式对照。IA-32 九线程仍多 16 B，未将差额归于单条指令。

|目标|配方|P9.5 镜像|中间镜像|P9.6 镜像|最终变化|可写节前后相同|
|---|---|---:|---:|---:|---:|---:|
|thumbv7m|p2|1783|1783|1783|0|1048|
|thumbv7m|p7|6320|6328|6320|0|2152|
|thumbv7m|clock|1316|1316|1316|0|1048|
|thumbv7m|threads|8536|8552|8536|0|5368|
|thumbv7m|events|6017|6017|6017|0|2112|
|thumbv7m|monitor|3312|3312|3312|0|1128|
|thumbv7m|actuator|3314|3306|3306|-8|1112|
|thumbv7m|gateway|5984|5992|5976|-8|4432|
|i686|p2|2720|2720|2720|0|22708|
|i686|p7|12315|12315|12299|-16|26868|
|i686|clock|2219|2219|2219|0|22704|
|i686|threads|11409|11441|11425|16|23824|
|i686|events|7756|7756|7756|0|20700|
|i686|monitor|8722|8722|8722|0|22788|
|i686|actuator|8805|8805|8805|0|22772|
|i686|gateway|8389|8389|8373|-16|35256|

## 重放

在工作树根目录运行，模拟器依赖位置和固定输入见 [P9](../p9/README.md)。Python 仅负责实验。先用最后一条命令复核归档。重新构建时按顺序执行其余命令，保留每份 JSON 到同名文件所在的新目录，再将最后一条命令的首个目录换成新目录。路径或编译器改变会影响 ELF 摘要。

```powershell
$env:CARGO_INCREMENTAL='0'
python -B experiments/p96/check.py
python -B experiments/p7/external.py
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-startup --lib
cargo +nightly-2025-02-01 miri test --frozen -p tt-composition --test dispatch
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules --test memory
node experiments/p2/check.mjs
node experiments/p7/check.mjs
node experiments/p8/check.mjs
$env:P9_ONLY='p9,arm,pc,monitor,actuator,gateway'
node experiments/p9/check.mjs
Remove-Item Env:P9_ONLY
foreach ($t in 'thumbv7m-none-eabi','i686-unknown-linux-gnu') {
    cargo build --frozen --release --target $t -p tt-smoke --features probe --bins
    cargo build --frozen --release --target $t -p tt-irrigation --features boot --bins
}
python -B experiments/p95/measure.py
python -B experiments/p95/audit.py experiments/p96 experiments/p95
```
