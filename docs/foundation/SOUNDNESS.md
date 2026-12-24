# 可信底座安全不变量台账

[R37 基线与实验](R37.md) · [F1–F12 定义](R37-R46.md) · [R36 行为台账](../route-a/INVARIANTS.md)

当前为审计起点。以下“可信”表示其错误可能破坏安全，必须审查；不表示已证明。生产内核单核、串行异常、无 DMA、固定板级配置。假设编译器、core、必要 alloc、链接器、处理器和内存映射正确，可信引导只初始化一次。尚未对任意 Safe Rust 客户给出健全性保证。A、B 两档在 ARM 和 IA-32 均未通过。

## 一、从机器操作反向追踪

[逐位置清单](../../results/foundation/r37/sites.csv)按下表键归类。行号对应 R36。ARM 指 [machine.rs](../../platforms/arm/board/machine.rs)，PC 指 [pc.rs](../../platforms/ia32/pc.rs)，IA 指 [machine.rs](../../platforms/ia32/machine.rs)，堆指 [arena.rs](../../platforms/shared/arena.rs)。[ARM 汇编](../../src/foundation/switch.s)及 [IA 汇编](../../src/foundation/boot.s)另计。符号与构建依赖分别查 [linked.csv](../../results/foundation/r37/linked.csv) 和 [baseline.json](../../results/foundation/r37/baseline.json)。

| 键与入口 | 安全决策 → 机器操作 | 目前必须审查的事实与维护者 | 替换后仍需复核 |
|---|---|---|---|
| arena，ARM stack_tops | 初始化静态空间 → 创建可变切片并按偏移建栈 | ARM Space、[Heap](../../src/storage/heap.rs)、[布局](../../board.ld)保证独占、长度、对齐、无重叠且切片在启用 PSP 前结束 | SLOT/COUNT、头部尺寸或分配算法变化须重验布局 |
| heap，kmalloc / kfree / GlobalAlloc | 账本授予 → 基址加偏移，释放按起始地址查回 | [Book](../../src/storage/memory.rs)、[Buddy 适配](../../platforms/shared/buddy.rs)和调用者承担布局、互斥、存活、原地址归还与不展开 | 更换账本需复核 take、put、release_offset；CheckedBook 只保护选定路径 |
| lock，堆 locked | 保存屏蔽状态 → 借用静态 STATE → 恢复 | 端口负责屏蔽与原值恢复，闭包不得嵌套重借，NMI/故障不分配，panic 不返回 | 更换回调或可分配策略需复核重入和中止 |
| frame，boot/setup、handle/route、frame | 恢复目标 → 构造裸帧、获取全局独占状态 | [Task ABI](../../src/tasks/task.rs)、[范围](../../src/foundation/port.rs)、[适配器](../../platforms/shared/lifecycle.rs)、[controller](../../src/tasks/controller.rs#L389)共同承担已初始化、SP 归属、唯一激活、合法入口和最后访问 | 新队列、控制器或终结器必须追到 init、resume、route、release 及汇编返回 |
| payload，SVC/int、output、print | 读取服务参数 → 生成字切片或字节切片 | 两端校验范围，调用者、参数封送和保存帧还须保证对象有效、已初始化、无排他冲突，打印格式与游标一致 | 更换服务协议需复核长度运算、游标、实参个数、帧和数据区分离 |
| rx，drain、reply | 从阻塞记录取目的区 → 构造可变接收区、写回复 | [Workers/Receiver](../../src/system/runtime.rs)、当前任务和设备端点负责独占及恢复前的写入完成。归属范围检查不能单独确认寿命 | 更换接收构件要复核阻塞、终止、注销、部分接收和迟到中断 |
| io，寄存器、端口和等待 | 控制台、串口、SVC、停机 → volatile、in/out、内联汇编 | 寄存器映射和板级代码决定许可地址、宽度、副作用及中断顺序，串行异常下不得留下冲突借用 | 新设备和特权操作逐一审查，无 DMA 结论不得继承到 DMA |
| vectors，register/configure | 入口选择 → 更新向量、描述符和屏障 | ARM 条件向量表含函数指针类型；IA 依赖链接符号、IDT 和启动 ABI。入口有效期和可达中断集合由机器层控制 | feature、优先级或回调替换后核对所有可达入口 |
| test，compare_print、exercise | 条件 FFI 与堆自测 → C 调用、两次测试释放 | 文件级统计含这些位置，按镜像区分链接情况，不能把诊断依赖计入所有生产配置 | 若启用，单列外部代码、ABI 和地址不逃逸 |
| asm，reset/switch、_start/stub/enter | 硬件保存 → 软件保存 → 切换与异常返回 | 链接脚本、处理器、入口汇编、Frame 布局、特权与栈上界相互依赖；覆盖初始入口、每次恢复和尾部 | 换目标、优化、栈布局、任务调用链均需重核 |
| build，SDK 与 Cargo | 清单/特性 → 选择依赖和 guard、生成类型绑定 | [component_model.py](../../sdk/component_model.py#L287-L302)、[compose.py](../../sdk/compose.py)、受审查清单和构建流程能改变实际保证。源级 forbid 不能审计依赖、生成代码或链接产物 | 当前按可信构建管理；R38 对过程宏、脚本、链接、FFI 单独做准入 |

## 二、不变量状态

“局部”只有指定路径的证据，“假设”需要外部事实，“未闭合”不能对所有客户作保证。每项须在后续追加入口、初态、成功与失败转移、对应证据和失效条件，不覆盖先前结果。

| 项 | R37 状态与证据 | 未完成条件与负责人阶段 |
|---|---|---|
| F1 区间独占 | 局部。CheckedBook 对活动区间检查，定长探针有回收前拒绝 | R39 将真实内存授予与算法建议分离，覆盖可变长和重入 |
| F2 布局与有效性 | 局部。端口和 Heap 有界；整数范围不能证明初始化 | R39/R41 核查来源、对齐、算术、初始帧和部分构造失败 |
| F3 有效所有者 | 局部。探针两槽代次耗尽保守关闭 | R39/R40 绑定真实域、实例和释放权限，遗忘只允许泄漏 |
| F4 栈归属 | 局部。固定槽及预设入口，见 [布局](../../results/foundation/r37/stacks.csv) | R40 私有栈实例与共享栈嵌套顺序分别建模 |
| F5 最后访问 | 局部。[288 轮](../../results/foundation/r37/frames.csv)均符合限定窗口；探针 detach 是外部输入 | R40/R41 由可信切换点产生脱离证据，覆盖待写回和返回尾部 |
| F6 栈界 | **未闭合**。[入口](../../results/foundation/r37/entry.csv)先保存，水位不证明全路径 | R42 未知调用、异常预算、故障栈和未覆盖库一律拒绝准入 |
| F7 上下文完整性 | 未闭合。部分入口仍接收 usize | R41 隐藏 SP、异常返回状态和原始入口 |
| F8 唯一激活 | 假设。单核串行与现有调度状态配合 | R41 独立验证候选、当前实例及冲突激活 |
| F9 借用与并发 | 假设。中断门、优先级、屏蔽与无重入 | R43 检查嵌套、回调与原屏蔽状态恢复 |
| F10 敏感状态 | 局部。机器代码位置集中，无客户地址空间隔离 | R38/R43 核查公开能力、端口权限、生成路径和所有间接依赖 |
| F11 异步访存 | 局部。原有借用协议和串行端点 | R43 停写事实归可信端点；取消、超时不直接释放 |
| F12 异常退出 | 假设。现有 panic/故障停机与回滚路径分散 | R38–R45 初始化一次、重入、异常、遗忘和每个失败出口逐项审计 |

## 三、复核范围

冻结映像、调用约定、编译器、链接脚本、中断拓扑、池粒度或设备协议变更时，相关行降回待复核。更换策略首先复核其可达的表项，只有证明所有必要状态由底座维护、接口不依赖客户善意，才能将该策略移出内存安全 TCB。即使完成该论证，机器栈预算仍须针对最终镜像重算。队列公平性、结果顺序等另查 R36 行为台账。

## 四、R38 独立底座增量审计

[运行时](../../src/foundation/runtime.rs) · [公共层](../../src/foundation/lib.rs) · [unsafe 逐点清单](../../results/foundation/r38/sites.csv) · [范围与复测](R38.md)

本节只适用于固定的两个外部程序与受审构建。R37 的 port.rs、switch.s、boot.s 已移至 src/foundation。旧适配路径的职责继续按上表审查，完整内存安全 TCB 尚未闭合。

| 公开面或可信操作 | 底座承担的责任 | 剩余条件和验证 |
|---|---|---|
| Stack::new、frame、payload | 类型参数要求帧非空且不超过容量，对齐为 2 的幂且整除帧长。检查顶地址溢出、对齐、帧后范围与长度加法。只返回布尔值 | F1–F4 仍需调用者确定真实分配、活性、初始化和访问权。整数范围命中不能授权解引用。边界和溢出用例经 Miri |
| Program::Events、Threads | 只接受静态回调表或两个函数指针。没有客户可实现的底座 trait、泛型回调或裸地址入口。Program 可复制，复制描述不会启动第二个实例 | F4、F8。可信 shim 在 boot 中调用一次，客户初始化期间不能获得 Thread。程序不返回或无限循环可能阻塞系统 |
| Console::write、Thread::write | 同步消费共享切片，不保留指针。串口和寄存器由私有模块选择。Console 无状态，可 Send/Sync，字段私有 | F9–F11。单 CPU、无异步 IRQ、无 DMA、串行输出。旧 UART RX 路径仍需停写事实和独立借用协议 |
| Thread::yield_now | 私有构造，PhantomData 使 Thread 不可 Send/Sync，不可复制。回调只获得短期独占借用。Trap 在底座读取保存的服务号 | F7–F9。ARM SVC 11，IA-32 INT 255 且 IF 清零。退出清除本槽，恢复取走保存点。双平台 A1/B1/A2/B2/B3 顺序和两项 trait 拒绝用例。无抢占、无多核结论 |
| SPACE、TASKS、STATE | 初始化一次，两个对齐静态槽不交叠，首次帧由底座填充。读出任务描述和序号后才执行客户代码。dispatch 内独占状态，不回调客户 | F2–F5、F7–F10。单次启动、正确链接、无嵌套切换、硬件帧 ABI、整数上下文和禁用浮点扩展的假设仍受信。槽不回收，未证明动态同址复用 |
| 异常返回与栈界 | dispatch 先检测向量、当前帧范围和命令，异常停机。panic=abort，正常回调返回后由底座发出退出，不依赖客户析构 | **F6 仍有条件**。检查发生在异常自动压栈和软件保存之后，无法覆盖首次写入。客户函数、初始化、MSP、内核栈及异常路径需受限。F12 仅有停机和正常退出，无任意故障恢复保证 |
| 构建和链接 | shim 独占导出符号，客户使用固定编译驱动和审核白名单。无客户 Cargo 扩展。校验编译诊断、依赖及最终符号 | F10、F12。Rust 编译器、sysroot、链接脚本、目标配置和宿主受信。审核放行新摘要前需复查客户代码、栈和调用链。旧 SDK 仍属于可信构建路径 |

Miri 只执行可移植逻辑。ARM 和 IA-32 的机器操作有模拟器串口记录，没有由 Miri 或形式证明覆盖。所有未迁移接口仍受原有调用条件约束，不能据此移除旧上层 TCB。
