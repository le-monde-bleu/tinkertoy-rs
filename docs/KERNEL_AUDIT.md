# 第九轮 · 原版 C++ 与 Rust 内核逐模块核对

本文保留第九轮的历史结论。复算本轮使用提交 ba85fa8，当前代码与对照脚本见[第十轮修复及回归](COMPATIBILITY.md)。

基线为 [Rust 70a1106](https://github.com/le-monde-bleu/tinkertoy-rs/commit/70a1106) 与 [reference.py](../tools/reference.py) 固定的作者源码。比较对象是原版，未将第七、八轮的 C++ 修复副本当成原版。审计没有改动任一内核。

**Rust 可以运行三个演示系统，但没有完整复现作者提供的内核构件库。** 对现有应用，先看事件、消息、线程和上下文是否完成预期任务。对框架，还要检查可选实现、调用契约、资源上限以及遇到相同输入时选择的下一项任务。应用通过不代表后面这些条件也都满足。

## 1. 同一统计范围下的差额

| 模块 | C++ 有效行 | C++ 去重 | Rust 有效行 | 原始差额 C++ 减 Rust |
|---|---:|---:|---:|---:|
| 调度 | 1389 | 1389 | 375 | 1014 |
| 执行、任务与控制器 | 636 | 636 | 523 | 113 |
| 内存管理 | 791 | 791 | 424 | 367 |
| Rust 模块声明 | 0 | 0 | 13 | −13 |
| **核心小计** | **2816** | **2816** | **1335** | **1481** |
| 打印 | 674 | 674 | 228 | 446 |
| 其余基础库 | 1308 | 1308 | 0 | 1308 |
| ARM 启动、服务、驱动、三套装配 | 2145 | 1666 | 576 | 1569 |
| **合计** | **6943** | **6464** | **2139** | **4804** |

[模块表](../results/2026-12-18-audit/modules.csv)和[逐文件及行区间](../results/2026-12-18-audit/files.csv)可复算。Rust 将 kernel.rs 和 scheduler.rs 归入调度，runtime.rs、task.rs、controller.rs、events.rs、attributes.rs 归入执行。边界跨文件，例如 ARM Frame 算在 Rust 执行层，原版 Context.hpp 位于 ARM 层。其他基础库的 0 表示 Rust 没有另列通用库文件，相关逻辑也可能在分配器、调度器、驱动或 core 中。

统计 ARM 三应用的源码并集，C++ 一侧包含 C 和内联汇编，Rust 一侧包含 switch.s。去空行、注释，保留花括号、声明、宏、条件编译和未实例化组件。去重只折叠同语言内去注释、去行首尾空白后整份代码行序列相同的文件。排除 CMSIS、测试、控制器工具、应用函数、CoAP 翻译器、第三方 RTOS 和 IA-32。保留系统调用封装、消息格式、阀门状态和内核入口。Rust 的 src/monitor.rs 是主机示例模型，未计入。原版头文件中的通用消息工厂整体计入，Rust 只计 wire.rs 的消息和 Gate 部分。

沿用上一轮排除链接脚本的口径，但 Rust 的向量表实际放在 [board.ld](../board.ld) 中。若双方都加上链接脚本，则分别为 7123、2160 行，去重后为 6524、2160 行。代码行数不代表链接后的机器码、运行内存或论文表 VI 的人工装配工作量。

## 2. 哪些能力相同，哪些不同

下表的“已验证”只覆盖写明的行为。“部分”表示有对应机制，但接口、边界或策略不同。“未提供”指在本次源码范围内没有找到等价入口。作者源码中存在的模板不一定都能在原版三个 ARM 镜像中实例化。

### 调度与策略装配

对照 [原版 Scheduler](https://github.com/0xTinkertoy/Scheduler/tree/aeda1941af4f819eed57540ed9b8c55486af6724/Sources/Scheduler)、[kernel.rs](../components/scheduler/src/kernel.rs)、[scheduler.rs](../components/scheduler/src/scheduler.rs)、[runtime.rs](../components/execution/src/runtime.rs)。

| 原版构件 | Rust 实现与核对结论 |
|---|---|
| Assembler、Traits、Constraint | 部分。原版分别选择策略、创建、终止、阻塞等处理器，并用 concepts 检查能力。Rust 用 Policy、OnCreate、Rules、泛型和常量参数组合，Multi::handle 集中匹配十类事件。能替换若干决策，但无法逐项替换整个处理器，也没有全部原版能力约束。 |
| FIFO、PrioritizedSingleQueue | 基本顺序已验证。原版可选侵入式链表、STL 和虚接口，Rust Kernel 用固定数组，优先插入、取首后搬移。FIFO 出队随队列长度增长，超过容量返回错误。相同顺序不代表复杂度相同。 |
| PrioritizedMultiQueue、PolicyMaker | 部分。Multi 用固定槽位和固定层数，按高到低扫描，Rules 可调同层顺序。未提供稀疏 map、按需创建销毁异构策略实例、虚策略对象等组合。原版是 8 种多队列实现，Rust 最接近静态同构数组。 |
| PolicyExtension、Delegate | 部分。on_ready/on_next、before、demote、quantum 有对应用途。原版可串联多个入队和出队扩展，并可挂接运行期委托。Rust 使用单个规则类型，回调拿到任务编号，不能直接等同于接收可变任务指针的扩展。 |
| 创建、终止、让出、阻塞、唤醒、杀死 | 常用路径已验证。原版部分接口以空指针表示批处理的中间操作或收尾。Rust 每次 handle 都执行选择，没有同样的批处理协议。原版 TaskKilled 禁止杀当前任务，Rust Kill 支持运行中任务。**同级抢占唤醒次序不同**，见实验。 |
| 调整他人及自身优先级 | 部分。原版 TaskSelfPriorityChanged::Balance 重新入队再选择。Rust SelfPriority 转发到 Priority，只有存在更高就绪层才触发默认抢占。**降到与等待者同级时，等待者能否立即运行不同**。 |
| TimerInterrupt、QuantumUsedUp | 部分。原版可由任务自身 tick、记录和重装配额。Multi 使用调度器全局 remaining，选中任务时重置，支持按层配置、降级和禁用 tick。尚不能保证抢占后剩余时间片与逐任务记账等价。 |

这两处同级调度反例属于可选框架策略。Monitor 实际用抢占事件，Actuator 和 Gateway 用协作 FIFO。不能将两个反例直接解释成三个应用出现了错误输出。

### 执行、任务控制块和系统调用

对照 [原版 Execution](https://github.com/0xTinkertoy/Execution/tree/22df9e9ab55ab9e7d325504b614452e038280908/Sources/Execution)、[任务接口](../components/task/src/task.rs)、[属性](../components/task/src/attributes.rs)、[注册表](../components/event/src/events.rs)、[控制器](../components/task/src/controller.rs)。

| 原版构件 | Rust 实现与核对结论 |
|---|---|
| SharedStack、Dedicated、Recyclable、标识/优先级/状态 | 部分。Task 泛型、空元组和 Packed 可组合，4+2+2 位字段有测试。原版有独立字段及依赖外部字段的混入版本，通用标识可用 UInt32。Rust 常用 id 为 u8，Packed 为 4 位，Controller 最多 256 个槽位。 |
| Dispatcher、ContextSwitcher、Injector | 例程可运行，扩展顺序不同。原版 dispatch 在切换前对 prev/next 运行注入器序列。Rust 异常入口调用 route 后才执行 common，真正的构帧与兄弟事件重建在板级路径中完成。不能把 common 当作原有注入接口的完整复现。 |
| TableBasedEventController、SendEvent、HandlerReturn | 已验证嵌套、协作、父帧恢复和重绑。原版通过用户 trampoline 传回 oldStack，Rust 由内核维护父帧，活动深度和待处理容量均为 4，事件 ID 限 1–3。服务 12 注销及忙碌保护为 Rust 扩展。原版传事件数据处仍是 TODO，不归为 Rust 单方遗漏。 |
| CreateThread 初始化器和服务生成器 | 部分。原版有分配、外部指派、可回收栈、标识、优先级、上下文及可变参数组合。Rust 用 Chain、闭包和 Controller::create_from，后者固定取大小、级别、入口三个参数，构帧失败回收。未提供全部可变长参数生成器。Gateway 是四个常驻槽，动态生命周期只在独立示例验证。原版 Gateway release 本身为空。 |
| SVC 取参、错误返回 | 部分。原版通过 va_list 顺序取参，Rust 在板级检查地址后取最多三个外层参数字。原版未知服务走 pfatal，Rust 设备普通未匹配服务返回 u32::MAX。原版打印服务调用后直接返回任务，Rust 还写回输出长度或错误码。 |

### 内存管理

对照 [原版 MemoryAllocator](https://github.com/0xTinkertoy/MemoryAllocator/tree/c7d9655b248e3480f08ccb0663b1416501647118/Sources/MemoryAllocator)、[memory.rs](../components/memory/src/memory.rs)、[heap.rs](../components/memory/src/heap.rs)、[overlay.rs](../components/memory/src/overlay.rs)。

| 原版构件 | Rust 实现与核对结论 |
|---|---|
| MemoryAllocatorImp、MemoryAligners | 部分。Rust 用 Book、Aligner 和返回令牌代替虚调用与裸指针，支持原长、常量、向上取二次幂。Constant 仅接受二次幂对齐，原版常量算法允许 3。未提供原版全局 kmalloc/kfree 接口。 |
| FixedSizeResourceAllocator | 部分。原版要求请求大小等于槽大小，位图可有多个存储单元。Rust Fixed 和 Fast 共用 u32 位图，最多 32 槽，非零且不大于槽大小即可。原有 pools 测试明确接受小请求，不能作为两版契约一致的证明。 |
| FastFixedSizeResourceAllocator | 部分。原版块内双向链表，释放排到队尾。Rust Fast 是位图，FastList 才是块内链表，单向偏移、释放插到表头，初始区域尾部不足一块时直接舍去。复用顺序不同。 |
| FreeListAllocator | ARM Heap 已验证首适应、两侧合并、16 B 块头及所有者检查。原版初始化会尝试对齐起始地址，Rust Heap 以切片起点为偏移零，依赖调用方保证基址对齐。另一个 FreeList<N> 用有序已占区间表示空间，受条目数量限制，不能用它证明原版堆布局一致。 |
| BinaryBuddyAllocator | 部分。Rust Buddy 支持按二次幂分裂与释放后合并，使用占用位、递归搜索和显式令牌。原版以树位图区分空闲、分裂、已分配，支持从指针查块及调试树输出。对象大小实验和基本分配测试均不足以证明碎片条件下的选择顺序、任意序列或元数据语义等价。 |

### 基础库、板级适配与三个应用

| 模块 | 核对结果 |
|---|---|
| [TinkerLibrary](https://github.com/0xTinkertoy/TinkerLibrary/tree/c849f0b402e4015ecae6e7c0bfa1017c982d87ef/TinkerLibrary) 类型、内存、数值工具 | Rust 使用固定宽度整数、切片、字节序转换、位运算等完成所用路径。原版 ByteSwapper、StaticBitVector、ClosedRange、LinkedList 等没有一对一的通用接口。Rust Fast 用 trailing_zeros 找空位，不能从这一处推断完整实现了原版全部位向量操作。 |
| Print、Debug、BytesPrinter | [kvprintf](../components/services/src/print.rs) 的整数、进制、宽度、精度、字符串和指针子集通过 ARM 输出对照。Rust 有 4096 字节限制和参数地址检查，未提供同名 sprintf/snprintf/vsnprintf C 接口和完整调试宏、字节转储体系。原版 Print.h 默认也禁用浮点、指数和 long long。普通 cpp 镜像又把 kvprintf 宏置空，打印功能应以原版 demo 或 Print.c 探针比较。 |
| [Architecture/ARM](https://github.com/0xTinkertoy/Architecture/tree/72dc2001db8a540cd04f89c7f0a62dc608892fac/ARM)、Runtime、Bootloader | [switch.s](../platforms/cortex_m3/switch.s) 加 [板级模块](../systems/common/arm/mod.rs) 验证了复位、SVC、MSP/PSP 和异常返回。原版有 RAM 向量表、VTOR 迁移和运行期注册/注销。Rust 固定链接向量，故障入口自旋，未提供原版动态 ISR 接口或 C++ 全局构造析构链。 |
| Monitor | 周期采样、干湿转换、优先级事件、处理器重绑通过。C++ 以控制块地址比较优先级，Rust 使用事件 ID，等价依赖表顺序。Rust 限制可注册入口并新增注销。原版 0–5、15、22 的路径有对应实现，UART 半帧处理故意改为非阻塞。 |
| Actuator | 协作 FIFO、开关阀、缺水告警与补水确认通过。C++ 映射 1–7、22，Rust 额外支持 0、12。原版重复创建空闲上下文与 UART 空中断等待均不作为需要保留的行为。 |
| Gateway | 三个翻译线程、一个空闲线程、分段阻塞接收与计数返回通过。服务 3–5、异常 22 有对应实现。Rust 拒绝越界或零长接收，按等待者屏蔽 RX，避免清除仍含数据的中断。用户态协议翻译不计入本次内核规模。 |
| IA-32 补充检查 | 原版 Architecture/x86 含描述符、GDT、IDT、端口 I/O 与系统调用。Rust [应用入口](../systems/common/pc/mod.rs)、[硬件配置](../boards/pc/mod.rs)、[独立内核实验](../ia32/kernel.rs)覆盖启动、int 255、定时器、串口和独立跨特权级演示。应用本身仍同特权级，未证明原版架构库全部接口等价。这部分不混入 ARM 计数。 |

## 3. 九组双端对照

实际编译作者头文件和 Rust 库。主机 Windows x64，MinGW GCC 15.2.0，C++20，rustc 1.82.0。代码见 [C++ 调度与固定池](../tools/audit/cases.cpp)、[C++ 快速池](../tools/audit/fast.cpp)、[Rust 对照](../tools/audit/cases.rs)和[逐项输出](../results/2026-12-18-audit/cases.csv)。两个 C++ 池头各自定义同名 ResourceBlock，故分开编译。

| 输入与观察量 | 原版 C++ | Rust | 判断 |
|---|---|---|---|
| A 降至与已等待的 B 同级，选谁 | B | A | 不同 |
| A 正运行，唤醒同级 B，选谁 | B | A | 不同 |
| 空闲时唤醒 B | B | B | 一致 |
| A、B 同级按序进入，首个任务 | A | A | 一致 |
| 4 字节按 3 对齐 | 6 | 拒绝 | 不同 |
| 9 字节按 8 对齐 | 16 | 16 | 一致 |
| 8 字节固定槽申请 4 字节 | 拒绝 | 成功 | 不同 |
| 同一池再申请 8 字节 | 成功 | 成功 | 一致 |
| 三个块取出两个，释放第一个，下一次立即复用它吗 | 否 | 是 | 不同 |

A 编号 0，B 编号 1。C++ 在同级选择点使用 FIFO::Normal::StlQueueImp，分别调用 Balance 和 RunNextWithIdleTaskSupport。降级测试直接设置优先级已相同、B 已就绪的后置条件，未测试改优先级的外层调用。Rust 运行 Multi<2,2,true> 默认规则，快速池选择实际使用块内链接的 FastList。对齐结果 0 表示 None。九组是为边界挑选的样本，不能从 4/9 推算复现率。FIFO 的差异描述的是这两个具体抢占处理器，不能推广到所有策略。

## 4. 4,804 行差额应该怎样解释

[来源汇总](../results/2026-12-18-audit/inventory.csv)和[逐段证据](../results/2026-12-18-audit/bands.csv)按原版代码区间分类，先剔除整文件重复，再给剩余行分组，组间无重叠。表中数字是**原版涉及的物理行数**，不能直接当作某种机制节约的净行数。

| 类型 | 原版行数 | 如何解释 |
|---|---:|---|
| 重复文件 | 479 | 两份额外 Bootloader 共 98，PL011 共 248，Console 共 12，重复的 Message、EventController、Trampoline 构帧分别 89、6、26。共享板级模块的收益可以在 C++ 实现。 |
| 默认配置不走的代码 | 262 | Print.c 选定的关闭分支含条件指令 231，Buddy 的 DEBUG 段 31。它们计入源码，但不应当成默认镜像缺失的活跃功能。 |
| 未逐一提供的调度选择 | 413 | 13 个队列变体的定义范围共 380，PolicyMaker.hpp 33。FIFO、单优先级队列、多级队列原有 4、4、8 个实现；各保留一种最接近的参照，其余包括 STL、虚接口、动态策略组合。基础排序能力仍有，组合自由度减少。 |
| 其他接口或诊断范围 | 167 | Debug 与 BytesPrinter 147，三个缓冲区输出包装 20。Rust 仍有断言、错误返回和输出回调，但没有同等工具面。 |
| C++ 运行时依赖 | 85 | C++Support 65，ARM crti/crtn 20。Rust 裸机路径不依赖这些入口，也没有提供通用 C++ 运行环境。此处同时涉及语言 ABI 与构建选择。 |
| 语言和库替代，部分接口收窄 | 600 | 类型和约束辅助 65、位操作与字节序 494、内存函数 32、回调输出包装 9。Rust 有 derive、整数方法、切片和闭包，但没有逐一复刻通用 API。C++ 也可复用库或编译器内建。 |
| 容器与数据结构换型 | 505 | LinkedList、Listable、StaticBitVector、ClosedRange 改为定长数组、槽号和局部位图。减少通用代码，也改变容量、复杂度、复用顺序。 |
| 其余文件中的语法与日志 | 358 | 241 个 include 行和 117 条日志调用起始行，未重复计算上面各段。Rust 仍有 use、模块声明和错误路径，不能把这些行全部算作净节省。 |
| 其他实现 | 4074 | 包括两版都要完成的任务、驱动、算法及未单独拆出的能力差异。不能把剩余差额自动归给 Rust。 |
| **原版合计** | **6943** | 与 Rust 2139 行相减得到 4804。 |

**可以直接量化的净影响**是相同文件去重后，差额从 4804 降至 4325。对核心而言，调度层贡献 1014/1481，约 68.5%。只把原版 413 行调度变体及工厂移出比较，调度差额会从 1014 降到 601；其余 601 仍混有不同接口、语法和数据结构。这个敏感性计算没有证明裁剪后的两版已经等价。

**能明确指出的 Rust 机制**包括用枚举携带事件参数并集中匹配、用泛型和关联约束选择策略、用闭包和 ? 组织可失败的初始化、用移动语义及切片约束内存访问。例如 Chain 串联失败时短路，Controller 在构帧失败时仍须显式归还栈。与之对应的原版也有 concepts、模板和可变参数折叠。两版同时改变了接口和策略数量，现有数据无法识别只换语言的净收益。需要在相同策略、容量、失败契约、日志和 ABI 下分别实现和测量，才适合报告这一数字。

## 5. 核验与后续优先级

从仓库根目录运行。需要由 tools/reference.py 指定的未修改 target/ref，主机对照另需 g++ 和 rustc。默认只核对已归档的数据，--write 会更新归档。

```powershell
python tools/audit/run.py --host
cargo test
cargo test --features fmt-http
python tools/uart_trials.py
python tools/stack_trials.py
python tools/verify_ports.py --images
```

[统计与对照脚本](../tools/audit/run.py)的行区间绑定本次源版本，files.csv 保留以 UTF-8 和 LF 规范化后的文件摘要。升级源码时先复审区间。--host 验证当前观测是否和存档一致，已知差异仍以 same=0 明示。默认及 fmt-http 各有 22 项集成测试和 1 项文档测试通过。本轮还复算了[UART](../results/2026-12-18-uart/summary.json)、[栈实验](../results/2026-12-18-stack/summary.json)及[移植记录](../results/2026-12-18-ports/summary.json)，没有新跑硬件实验。

若目标是兼容作者的构件库，优先补同级调度与分配器契约的兼容选项，再验证批处理、逐任务时间片、动态策略和可变参数装配。若只维持当前三套应用，保留 UART 和空闲栈修复，并明确记录固定容量与错误语义。两种目标的验收标准应分开。
