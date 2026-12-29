# P10.6　构件可组合性与同功能对照

基线为 [P10.5 eebf551c](https://github.com/le-monde-bleu/tinkertoy-rs/commit/eebf551c9f4f742e8132283ae5c9a2623d1b7445)。在同一路径先用 git archive 提取基线，再应用[冻结的 P10.6 差量](from-p105.patch)，逐文件核对原始摘要。当前源码链接已指向 P10.7 的新位置。底座、应用、旧系统和编译参数相同。仓库外独立 Cargo 工程只使用三个本地库。两个版本都经过真实陷阱、分派器和返回路径。

## 怎样组合

[公共负载](node.rs)使用一个永久机器任务、两个有界逻辑任务槽和非抢占多级就绪队列。它将传感器号、级别和票号编码为一个字，请求接纳或撤销任务。比较 [P10.5 手写接线](manual.rs) 和 [P10.6 类型化接线](typed.rs)。开发者仍然决定服务编号、字段布局、调度策略和成功后的动作。下面摘录后者的组装形式。

```rust
type Props = With<Packed, (u8, u16)>;
typed_routes!(Node, Node { Admit => open, Cancel => close });

fn admit(port: &mut impl Invoke<Admit>, args: Admit) -> Option<u8> {
    port.request(args)
}
```

- [Operation、Invoke](../../modules/src/syscall.rs) 定义应用需要的最小能力。Admit 的回复是 u8，Cancel 的回复是 u16。高位非零的越界值被拒绝，合法票号 65535 与机器拒绝值 0xffffffff 可区分。`None` 合并业务拒绝与坏回复。失败原因有区分需求时应另定协议。
- [typed_routes!](../../composition/src/lib.rs) 和 [serve](../../modules/src/services/typed.rs) 从同一列表生成按状态类型区分的服务能力和已有静态表。编号由表查找一次。输入通过解码才调用处理器。例程可以独立替换，也可以在已选定操作的直接分支调用 `serve`。完整 32 位原始服务可通过 `raw { 34 => word }` 共用编号空间，参见[混合表测试](../../composition/tests/typed.rs)。
- [任务服务](../../modules/src/services/task.rs) 把构造、初始化链、Ready 检查、调度接纳和发布串联。调度选择与新槽号分开返回。这里首个逻辑任务常驻，调用方将其记录为 Running。其他调度策略需要自行提交后续状态变化。撤销必须先成功退出调度器，才消费记录并依次终结 I/O、[附加属性和基础属性](../../modules/src/task/with.rs)、可回收资源。
- 未接纳记录靠所有权丢弃回滚。第三方初始化器的外部副作用、调度器失败时的原子性、编解码互逆性仍有行为前提。槽号不带代次，票号只验证结果，没有授予资源权限。这里没有运行时创建或回收机器栈，也未引入 P11 以后的资源契约。

## 配对结果

|项目，单位 B|P10.5 手写|P10.6 组合|变化|
|---|---:|---:|---:|
|ARM Flash，含初始化数据|3984|4012|+28，0.70%|
|ARM .bss / 其中机器 STATE|152 / 148|152 / 148|0|
|ARM 栈区符号 STACKS / 内核预留|1040 / 2048|1040 / 2048|0|
|ARM 水位，内核含启动 / 任务|256 / 128|256 / 128|0|
|ARM 活动峰值，运行内核 / 任务 / 同时联合|128 / 128 / 256|128 / 128 / 256|0|
|IA-32 PT_LOAD 文件 / 内存|5655 / 28447|5719 / 28511|+64 / +64|
|IA-32 .bss / 其中 STACKS|22788 / 4096|22788 / 4096|0|

ARM 可用任务栈 1024 B，STACKS 含边界开销。IA-32 未采集动态栈。文件量按同长度根目录配对，IA-32 的 panic 路径会影响绝对值。两端各 12 次应用服务调用覆盖参数解码失败、未知号、初始化失败、接纳、容量满、拒绝移除活动记录、正常撤销、重复撤销和槽复用。再用一次底座写服务输出结束标记 `JOBS OK`。ARM 重放核对 13 次 SVC 和 13 次软件保存。P10 驱动中的 `p9` 只表示工作区镜像路径，版本由结果子目录和 ELF 摘要确定。

|未选择新增功能的配方|ARM Flash 前后|IA-32 加载文件前后|
|---|---:|---:|
|Clock|1316|2219|
|P7 通知|6320|12143|
|Monitor|2428|4242|
|Actuator|2412|4213|
|Gateway|3884|5884|

五个配方两端分别比较 UART、所有 SHF_ALLOC 节的名称、地址、长度与内容摘要，NOBITS 只比布局。十对分配节摘要相同。另查 Clock 不带 P7 工作任务和通知标记，所有受测 ELF 均未见 `__rust_alloc`。结论限本次工具链与配方，不推断任意组合都零开销。

## 规模和复杂度

沿用 P10 的 foundation、modules、composition 范围，去除独立测试和内联测试段，按 [scope.metrics](../../tools/n21/scope.py) 计有效行和语法项。语法计数不能替代路径分析或编译后的指令数。

|指标|P10.5|P10.6|
|---|---:|---:|
|核心文件 / 有效行|20 / 2814|24 / 2951|
|函数 / trait / 宏|266 / 32 / 5|279 / 35 / 6|
|分支 / 循环 / 短路|139 / 17 / 86|140 / 17 / 86|
|unsafe / 汇编匹配|46 / 11|46 / 11|
|独立工程差异接线有效行|92|67|

核心增加 137 行，较 P10.5 增 4.87%，较 P10 的 2809 行增 5.06%。明细为应用接口 9、类型化接线 46、任务服务 43、属性组合 34、模块导出 5。三个新 trait 分别描述操作、调用能力和配方对指定状态与操作的绑定。没有新 crate、堆容器、动态注册表或重复调度状态。下游公共负载另有 115 有效行，差异接线少 25 行。新增两份宿主测试合计 255 有效行，实验驱动和对照源码均在本目录，均不计入核心。

## 验证与复现

- [宿主 39 项](results/host.txt)和[新增路径 Miri 5 项](results/miri.txt)覆盖同客户端换提供者、错误解码、原始字共存，以及[真实有界分配器、初始化短路、接纳回滚、撤销与嵌套终结顺序](../../modules/tests/job_service.rs)。Miri 只运行宿主安全路径。
- [双端编译](results/reject.json)各 1 正例、13 反例。检查同号错误操作、跨状态误用、原始与类型化编号冲突、保留号、重复号、错误参数、回复、处理器、宽回复、缺少可写优先级或 Kill、永久任务误用终结接口、终结器类型错误。每项比对诊断码和关键字。
- 手写版的 [ELF 与源码摘要](results/p105/stats.json)、[串口](results/p105/uart.json)、[栈](results/p105/stack.json)与组合版的 [ELF 与源码摘要](results/p106/stats.json)、[串口](results/p106/uart.json)、[栈](results/p106/stack.json)逐项配对。同目录保留原始压缩 SP 变化流 `stack.gz`。

在本分支 P10.6 快照的仓库根执行。使用 rustc 1.82.0、nightly-2025-02-01 Miri、Node v26.13.1、Python 与相邻 N30 的 .emu、QEMU、v86 依赖。传入尚不存在的仓库外目录。Python 和 Node 仅用于验证。

```powershell
$env:CARGO_INCREMENTAL = "0"
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules -p tt-composition --test typed --test job_service
python -B experiments/p106/reject.py
python -B experiments/p106/run.py "$HOME/p106-run"
```
