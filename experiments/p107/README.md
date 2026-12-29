# P10.7　Dispatcher 迁移与十类 Module 职责审计

[工程方案](../../docs/type-safe-composition/P1-P20.md) · [追踪](../../docs/type-safe-composition/TRACKING.md) · [台账 J6–J8](../../docs/type-safe-composition/INVARIANTS.md)

## 判断标准与核对结果

做一个直接检验。去掉组装库后，手写配方仍应能调用、分派、执行和返回。构件自己的行为及接口归功能库，跨构件声明的生成归组装库，业务选择归具体系统。底座单独掌管现场和实际机器操作。审计限根 Cargo 工作区的九个包及对应下游示例，不统计工作树中保留的 N30 历史工程。

|Module|核对位置与决定|
|---|---|
|01 Constraints|保留在各能力接口、const 校验与配方绑定处。Table 负责所有入口都需要的编号约束。直接键的判别值和 TryFrom 由声明宏在调用方生成。没有额外约束表。|
|02 Scheduler|[Multi](../../modules/src/scheduler/mod.rs) 和[调度事件组合](../../modules/src/scheduler/assembly.rs)保留。Assembler 实际处理事件，持有调度器，Route 约束可发信号。此处的 assembly 只负责调度器内部组合。|
|03 Memory Allocator|[分配器](../../modules/src/memory/mod.rs)管理给定内存或有界账本。机器栈区间和帧校验仍由底座掌管。未发现算法写在组装库中。|
|04 Context Switcher|[机器入口](../../foundation/common/port.rs)校验窗口和动作，两端汇编保存、恢复。上层只能提出槽号或受限动作，不能提交任意 SP。保持原实现。|
|05 Execution State|[公共现场接口](../../foundation/common/lib.rs)及两端解码只在底座接触机器帧。Dispatcher 接收值类型 Request，不能改写现场。保持原边界。|
|06 System Call|将 Client、调用能力和参数回复协议归到 [syscall.rs](../../modules/src/syscall.rs)。绑定检查在 Client 实例化时执行。传输闭包由系统给出。实际陷阱仍在底座。|
|07 Dispatcher|[dispatcher.rs](../../modules/src/dispatcher.rs)统一维护标量表、状态例程表、请求和决定、保留号、直接映射、前后动作及分派。Recipe 只声明静态表形状。具体映射项留给系统。|
|08 Kernel Service Routines|从组装库移出 [serve](../../modules/src/services/typed.rs)。只处理已选操作的解码、业务调用与回复。任务和通知例程留在 services，Gateway 的帧长、读者数和设备接线留在系统。|
|09 Execution Models|[执行模型](../../modules/src/execution.rs)提供任务表、启动接纳及事件注册和嵌套规则。系统选择具体任务与处理器，底座校验嵌套帧。保留分工。|
|10 Task Control Block|[任务记录](../../modules/src/task/mod.rs)改为直接引用 syscall::Call。控制器、属性、回复槽与终结顺序留在 task，物理栈最后访问条件未变。|

[tt-composition](../../composition/src/lib.rs) 保留两个声明宏与名称导出。旧 `tt_composition::dispatch` 指向同一个 `tt_modules::dispatcher`。旧客户端、类型化操作和服务路径继续可用。无第二份算法、委托函数或表。宏产生的枚举解码和路由闭包仍可能在调用方生成机器码。

## 单向依赖和独立构建

- [实际 Cargo 依赖图](results/p2.json)中 tt-startup 和 tt-modules 均无其他包依赖，tt-composition 只依赖 tt-modules。框架的两个底层包由系统连接。功能库内，syscall 使用 dispatcher 定义的表契约，任务记录使用 Call，服务使用分派的值类型与业务能力。
- [独立构建](standalone.mjs)只复制两个库和 [P7 双任务入口](../../systems/smoke/src/p7.rs)。新工程物理上没有 composition 目录，离线解析只含系统自身、tt-startup、tt-modules。两端完成启动、非法请求拒绝和两次通知应答，见[串口与包清单](results/standalone.json)。需要声明宏的配方依旧依赖组装库。
- [宿主测试](results/host.txt) 39 项，[定向 Miri](results/miri.txt) 8 项。原 P7 四项通用测试已迁至 [tt-modules 的集成测试](../../modules/tests/dispatcher.rs)，直接键宏测试留在组装库。未重复运行未改动的内存算法 Miri。
- [双端拒编](results/reject.json)各 1 正 13 负，涵盖错误状态、同号异型、保留号、原始与类型化编号冲突、错参数与结果等。[外部正反例](results/external.json)复用 P3、P7，另检查缺少服务或 Wake，旧消费路径和新路径均可构建。

## 规模、资源与裁剪

以前一阶段 [P10.6 输入摘要](../p106/results/p106/stats.json) 为准。当时 P10.6 尚未单独提交，使用 eebf551c 加[七个文件的差量](../p106/from-p105.patch)恢复，统一 LF 后逐项核对。两版在同一仓库外目录按同参数交叉构建，使用 rustc 1.82.0、release、opt-level=s、LTO、单代码生成单元和 panic=abort。维护两端相同的应用、底座、链接输入、任务数和测试流。

|源码范围或语法项|P10.6|P10.7|
|---|---:|---:|
|核心文件 / 有效行|24 / 2951|24 / 2964|
|其中 composition 文件 / 有效行|3 / 175|1 / 41|
|系统接线有效行|948|949|
|核心函数 / trait / 宏|279 / 35 / 6|279 / 35 / 6|
|分支 / 循环 / 短路|140 / 17 / 86|140 / 17 / 86|
|unsafe / 汇编语法项|46 / 11|46 / 11|

按 P10 的核心范围统计 foundation、modules、composition，排除测试，系统接线单列。核心净增 13 行（0.44%），主要来自模块导出、兼容名称和导入。不能把迁出组装库的 134 行记作系统总节省。语法项是复杂度代理指标。

|相同配方|ARM Flash 前后相同（B）|IA-32 加载文件前后相同（B）|
|---|---:|---:|
|单任务标量 P2|1721|2583|
|双任务通知 P7|6320|12143|
|Clock|1316|2219|
|Monitor|2428|4242|
|Actuator|2412|4213|
|Gateway|3884|5884|
|类型化任务服务|4012|5719|

每对均核对串口、.bss、机器状态、任务栈符号与 PT_LOAD 内存量。ARM Flash 统计非 NOBITS 分配节，IA-32 文件量按 PT_LOAD 计。仅对同时经过三处迁移的类型化服务重放 ARM 指令级 SP 轨迹。两版运行内核、任务、同时联合峰值为 128、128、256 B，含启动的内核水位为 256 B。IA-32 未测动态栈。

[分配节差异](results/sections.json)逐节比较地址、长度和字节，保留差异总数与前 12 处偏移。最终目录 `p107-end` 中 ARM 七对一致，IA-32 三对一致。IA-32 的 P2、P7、Gateway 仅 .rodata 变化，与源码行号移动一致。P2 的三个值分别从 43、41、39 变为 45、43、41。IA-32 任务服务的两个 FnOnce 入口从按地址排列的 220、430 B 变为 430、220 B，.text 和 .rodata 均有变化。

[首轮布局](results/initial-layout.json)单列。首次对照目录 `p107-cmp` 未包含 P2。此时 ARM 的任务服务也出现了 180 B 和 310 B 两个入口的顺序交换。换到等长目录完成七组对照后，ARM 的这一差异消失。两次配对中已测相同负载的资源指标一致。布局变化不稳定，不能归结为迁移必然改变指令数，也不能从体积相同推断执行时间相同。

[裁剪诊断](prune.py)在临时副本为六条路径分别插入唯一、禁止内联的标记函数。两端分别检查五个负载的 ELF 符号。P2 只命中标量分派和原始调用，Clock、Gateway 命中通用分派、表查找和原始调用，类型化任务服务命中通用分派、表查找、类型化调用和服务适配，直接使用枚举的 Monitor 不命中这六项。每项均有正负样本。[标记结果](results/prune.json)只说明受测路径，实际开销来自无标记构建。

- P10.6 的[规模及 ELF](results/p106/stats.json)、[串口](results/p106/uart.json)、[栈](results/p106/stack.json)。
- P10.7 的[规模及 ELF](results/p107/stats.json)、[串口](results/p107/uart.json)、[栈](results/p107/stack.json)。各自另存压缩原始轨迹。

## 复现

从 P10.7 仓库根执行，沿用 [P10.6 的本机依赖](../p106/README.md)。选用不存在的仓库外目录。其路径长度会影响 IA-32 的诊断字符串。后两项复用配对目录。Python、Node、ELF 解析和模拟器都只用于实验。

```powershell
$env:CARGO_INCREMENTAL = "0"
$deps = (Resolve-Path "../tinkertoy-rs-open/target").Path
$pair = "$HOME/p107-end"
cargo test --workspace --frozen --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules -p tt-composition --test dispatcher --test typed --test dispatch
python -B experiments/p106/reject.py
python -B experiments/p7/external.py
node experiments/p2/check.mjs "$deps"
python -B experiments/p106/run.py "$pair" --p107
python -B experiments/p107/prune.py "$pair"
node experiments/p107/standalone.mjs "$deps" "$pair"
```
