# 第一阶段研究基线 A · P10.11 与原版 Tinkertoy

冻结提交 `d85212af67ce1400627af3692886b7bcfcee352a`，分支 `research/type-safe-composition`。[输入](results/inputs.json)固定 Git 归档和编译器，[清单](results/report.json)列出逐文件摘要、逐节大小和 ELF 摘要。P11 以后使用该提交做对照，不跟随分支移动。P10 旧结果用于追踪演进。本文不修改生产实现。

**结论。** 三个应用的外部行为在指定输入下可比，双方均能替换就绪策略并拒绝缺失接口。Rust 三个镜像的 Flash 和非栈静态 RAM 更小，预留 RAM 更大，Actuator 活动栈也更大。Gateway 同一 UART 窗口的客体指令更多。没有证据支持通用性能优势或全部组合安全。

## 对照设计

- 参照 [Tinkertoy 论文](https://doi.org/10.1109/TCAD.2022.3198907) 表 I、IV、VI–IX 和[各原仓库固定源码链接](../../docs/type-safe-composition/P1-P20.md)。把论文发表值、作者源码本地重建、运行修正版和 P10.11 四列分开。工程入口中的 `p9` 是沿用的测试标签，`pinned` 是 N30 参考号，本次 Rust 身份以 inputs 和镜像摘要为准。
- 原版 C++ 使用 GCC 11.3.1、-Os、动态分配、简单 panic。按[重建脚本](../p10/cpp.py)在临时副本生成原样和运行修正版，[六份 SHA-256](results/cpp-build.json)均与仓库历史镜像相同。原样只比较静态结果。运行版应用 [UART 覆盖](../tools/cpp.py)处理接收挂起、分片和重新使能，Actuator 另复用空闲现场避免栈持续增长。原目录不变。修正相对原样的 Flash 差分别为 −4、0、−8 B，非栈静态 RAM 为 +12、+12、0 B。
- Rust 1.82.0，release、opt-level=s、LTO、单代码生成单元、panic=abort，空 target。三份 ARM ELF 与 [P10.11](../p1011/uart.json) 逐字节相同。共同目标为 QEMU 9.2.4 LM3S811EVB Cortex-M3。IA-32 仅用 v86 验证 Rust 可移植性，未构造原版 IA-32 同应用基线。固定业务、输入和观测窗口，保留双方的原生构造方式。编译器、分配方式、驱动和错误处理均是混杂因素。

## 1　功能与可组合性

[分片回放](results/p9.json)每个应用各有 ARM C++、ARM Rust 和 IA-32 Rust 三份记录。核对输入、切分点、输出长度与内容。Monitor 输入湿度 65、25、65，含初始请求，响应 40 B。Actuator 21 帧含连续开关、缺水和恢复，响应 88 B。两者仅将首帧偏移 4–7 的地址归零。Gateway 三个工作任务加空闲任务，9 个 32 B 请求得到 486 B 响应，未屏蔽任何字节。覆盖固定协议子集，未测试任意 CoAP 报文、持续满载或真实传感器。

下表按论文逻辑职责划分。Rust 路径相对 [modules/src](../../modules/src)，机器部分见 [foundation](../../foundation)。细粒度正负例和裁剪证据见[覆盖表](../../docs/type-safe-composition/coverage.csv)及 [P10.11](../p1011/README.md)。

|Module|作者 C++ 入口或构造方式|P10.11 的对应能力和边界|
|---|---|---|
|Constraints|TaskConstraints、策略的任务要求|消费处 trait、关联类型和常量检查。约束随调用实例化，不做全图搜索|
|Scheduler|Assembler、ThreadScheduler 组合策略和事件处理器|scheduler 允许替换整体调度器，或单换 Ready、策略及事件处理器|
|Memory Allocator|MemoryAllocator 组合块、对齐、步骤和账本|memory 有定长池、Buddy 等有界分配方式，可换实现。三应用静态栈不等价于运行时堆分配|
|Context Switcher|ContextSwitcher、ThreadSwitcher|foundation 的异常入口、保存、校验与恢复，按目标成套替换|
|Execution State|ExecutionContext 与目标寄存器帧|foundation 的帧布局与切换器配套，上层只能使用受限视图|
|System Call|Syscall 和体系结构陷阱|syscall 的 Call、Client 约束参数和返回，底座处理真实陷阱和 ABI|
|Dispatcher|公共 Dispatcher 与 ThreadDispatcher 的映射|dispatcher 支持直接映射、表和钩子，配方在系统层指定|
|Kernel Service Routines|KernelServiceRoutines 与节点例程|services 组合类型化操作或专用处理器，只绑定所需服务|
|Execution Models|线程和事件执行、EventDispatcher|execution 与底座组合独立栈、共享栈和嵌套返回，阻塞语义受模型约束|
|Task Control Block|ThreadControlBlock 混入属性、栈和调用能力|task 组合属性、初始化、终结和控制器。机器现场归底座，应用可用精简状态|

**共同替换实验。** [脚本](replace.py)只在副本改变 Gateway 就绪队列，保留 FIFO 顺序和原等待队列、TCB、服务及业务。C++ [ThreadScheduler](https://github.com/0xTinkertoy/Kernel-Gateway/blob/9fd3f730039201cdaec994689cd6cc39cce0e3c1/Sources/ThreadScheduler.hpp) 将链表策略换成[四槽数组](queue.hpp)，限定四个永久槽，满时陷阱。Rust [Run](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 将 Fifo 换成 Linked<SLOTS,1>。两方向相反，不能据差值排名语言成本。

|ARM Gateway|基准 → 替换后 Flash / 非栈静态 RAM，B|故意破坏接口|
|---|---|---|
|C++|4264 / 268 → 4292 / 280|移除 next，实例化调用失败|
|Rust|3896 / 232 → 4056 / 232|传入 u32，缺 Ready 拒编|

[两份新镜像](results/swap.json)摘要均改变，九次分片输出与各自基准原始字节相同。该实验检查接口与所选轨迹，不能排除实现内部重复入队、遗漏唤醒等语义错误。另在工作区外用相同 Air 客户端构建 [6 种调度、服务和内存变体](results/field.json)及 [4 种分派变体](results/routes.json)，两平台共 20 次均输出 AIR OK。此项只评估 Rust 扩展性。沿用 [P10.11 裁剪对照](../p1011/prune.json)，不把十类职责换算成十个可任意独立卸载的包。

## 2　代码规模

[统一计数](report.py)按生产源文件去空行和两类注释，含汇编、声明、预处理和泛型定义，排除测试、工具、外部依赖及生成产物。C++ 复核 P10 的 138 个文件摘要，排除 CMSIS、Dependencies。Rust 排除测试目录、末尾 cfg(test) 模块和独立测试函数。属于文本估算。

|范围|作者 C++|Rust|
|---|---:|---:|
|复用层|10,791|3,037|
|三节点启动、接线及业务|2,301|604|
|合计|13,092|3,641|

C++ 复用层含 Architecture、Execution、MemoryAllocator、Runtime、Scheduler、TinkerLibrary。Rust 含 foundation、modules、composition，三应用为 systems/irrigation 468 行加 apps 136 行。Rust 复用公共接线和标准库 core，较少重复节点启动文件，并将帧和切换入口配套。双方通用库、目标和变体覆盖范围不同，差额不能归因于语言。论文表 VI 的 65、90、122 行只统计特定组装代码，不拿它们对比整库。

## 3　资源

表 VII 对照。单位 B，每格为 Flash / 非栈静态 RAM。Flash 按 ELF 有内容的分配节求和，含初始化数据，不含空洞。静态 RAM 按 SRAM 地址求和，扣除 .stacks。百分比以本地运行修正版为分母。

|应用|论文|本地原样|本地修正|P10.11|Flash / RAM 变化|
|---|---:|---:|---:|---:|---:|
|Monitor|2308 / 116|3269 / 216|3265 / 228|2358 / 80|−27.8% / −64.9%|
|Actuator|2277 / 119|3056 / 213|3056 / 225|2330 / 64|−23.8% / −71.6%|
|Gateway|3900 / 268|4272 / 268|4264 / 268|3896 / 232|−8.6% / −13.4%|

相对论文 Flash 则为 +50、+53、−4 B。原样本地构建已经比论文大 961、779、372 B，运行修正不能解释该偏差。未取得论文构建的完全相同工具链与链接输入。静态任务与按需链接减少了携带通用分配、管理和任务字段的需要，不能把所有节差计作抽象节省。

**预留量。** 两边每任务 1024 B 加 16 B 头或间隔，任务数 1、1、4。内核栈 C++ 1024 B、Rust 2048 B。按静态 RAM 加上述栈预算，本地修正版为 2292、2289、5452 B，Rust 为 3168、3152、6440 B。未计其他动态分配、链接空洞和未用池，不能当作实际峰值。

**表 VIII 对照。** [SP 追踪](../p10/trace.py)从任务开始后按 SP 及异常保存位置重放，保留挂起任务，计入 32 B 软件保存。下表为内核峰值 + 各任务独立峰值之和，末列为同一时刻联合峰值。0xA5 水位另存于 water，不与活动深度混算。

|应用|论文|本地修正|P10.11|联合峰值 C++ → Rust|
|---|---:|---:|---:|---:|
|Monitor|84+208=292|84+320=404|64+328=392|404 → 368|
|Actuator|88+192=280|84+216=300|96+240=336|300 → 336|
|Gateway|88+1056=1144|84+1208=1292|136+888=1024|1068 → 1000|

Monitor 内核少 20 B，任务多 8 B。Actuator 内核多 12 B、任务多 24 B。Gateway 三个工作任务各从 360 降至 264 B，空闲从 128 降至 96 B，抵消内核增加的 52 B。独立峰值总和少 268 B，同刻只少 68 B。任务局部缓冲和跨陷阱调用深度不同，不能把全部差值归给某一函数。轨迹只给出观测值，不是最坏栈界限。

[IA-32 路径对照](results/ia32.json)本轮 PT_LOAD 文件量为 3917、3960、5988 B，BSS 为 22720、22704、35156 B。另在长 8 字节的路径构建，三处诊断路径使三份加载量各增加 24 B，BSS 不变。仅替换路径字符串后只读节摘要仍不同，不能声称所有字节差都已解释。跨目录不要求 IA-32 ELF 哈希等同历史，核验业务结果并记录本次摘要。

## 4　执行性能

按论文表 IX 选择 Gateway 1000 次请求。用 [board.py](../tools/board.py) 生成 32 B CoAP，逐字节检查 54 B HTTP，单在途。每种测量独立启动 10 对虚拟机，组间交替先跑 C++ 或 Rust，每次先预热 10 次再计 100 次。每实现每种测量 1000 次均通过。[脚本](perf.py)分别保存原始纳秒和指令序号。

|[无插件回环](results/rtt.json)，ms|最小|中位|均值|样本标准差|P95|最大|
|---|---:|---:|---:|---:|---:|---:|
|C++ 修正|3.395|6.125|5.983|1.790|8.583|19.452|
|P10.11|3.365|5.921|5.618|1.366|7.652|10.643|

主机从 sendall 前到接收校验完成，两端 TCP_NODELAY。十组配对中位数各胜五组，主机调度、TCP 和模拟器等待混入时间，不能断言 Rust 更快。论文 ARM Fast Models 50 MHz 中位 0.67 ms、均值 0.66 ms，本文未复现该环境，不能直接比倍数。

|[客体指令](results/guest.json)，中位数|首读至末读|末读后至首写|首写后至末写|首读至末写|全窗均值|
|---|---:|---:|---:|---:|---:|
|C++ 修正|404|2195|424|3023|3058.1|
|P10.11|838|2545|597|3980|4007.6|
|差|+434|+350|+173|+957|+949.5|

[独立 QEMU 插件](uart.rs)记录 UART1 DR 的 32 次读与 54 次写，按首读、末读、首写、末写序号 a,b,c,d 计算 b−a+1、c−b、d−c。排除首读之前和末写之后的工作，包含期间异常、中断及等待路径。指令数中位增加 31.7%，不代表周期或端到端延迟。各列独立统计，中位数一般不可加。

[原版工作线程](https://github.com/0xTinkertoy/Kernel-Gateway/blob/9fd3f730039201cdaec994689cd6cc39cce0e3c1/Sources/User.cpp)将用户缓冲传给 sysRecvData、sysSendData。[Rust Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs)检查调用者，接收后通过八次 WORD 取回数据，[底座](../../foundation/common/port.rs)按 32 B 分块发送。分片栈轨迹中 UART 中断各 19 次，SVC 为 89 → 103。它支持两边跨边界传输路径不同这一判断。该轨迹与性能测量分开，WORD 也发生在末读之后，不能解释首段全部增量。优先调查接收中断和字节搬运，再评估批量传输，不能据此删减安全检查。

## 复核与复跑

在仓库根目录执行。离线核验需要 Python 3.11+ 和当前仓库的历史记录。完整复跑沿用 [P10 环境](../p10/README.md)，Windows x64、Rust 1.82.0 MSVC 和两目标、Node、同级 tinkertoy-rs/target 下的 ref 和 xPack GCC，以及 tinkertoy-rs-open 的 .emu 和 target 下的 pyelftools、v86 与 QEMU。使用冻结提交对应的测量工具，清除自定义编译选项，输出必须为新目录。

```powershell
python -B experiments/phase1/verify.py
python -B experiments/phase1/run.py "$HOME/phase1-repeat"
```

本次按子步骤完成并核验，run.py 串联相同步骤，临时构建目录随上下文释放。离线核验重放六条压缩 SP 轨迹、核对响应、构建摘要关联、替换记录和 4000 个样本的统计，不会重新执行编译器或 QEMU。复跑要求业务和接口判定一致，不要求时序和峰值逐次相同。性能插件只在主机加载，不进入目标可信底座。
