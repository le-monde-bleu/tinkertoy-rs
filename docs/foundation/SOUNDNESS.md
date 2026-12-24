# 可信底座安全不变量台账

[R37 基线与实验](R37.md) · [F1–F12 定义](R37-R46.md) · [R36 行为台账](../route-a/INVARIANTS.md)

当前为审计起点。以下“可信”表示其错误可能破坏安全，必须审查；不表示已证明。生产内核单核、串行异常、无 DMA、固定板级配置。假设编译器、core、必要 alloc、链接器、处理器和内存映射正确，可信引导只初始化一次。尚未对任意 Safe Rust 客户给出健全性保证。A、B 两档在 ARM 和 IA-32 均未通过。

## 一、从机器操作反向追踪

[逐位置清单](../../results/foundation/r37/sites.csv)按下表键归类。行号对应 R36。ARM 指 [machine.rs](../../platforms/arm/board/machine.rs)，PC 指 [pc.rs](../../platforms/ia32/pc.rs)，IA 指 [machine.rs](../../platforms/ia32/machine.rs)，堆指 [arena.rs](../../platforms/shared/arena.rs)。[ARM 汇编](../../platforms/arm/board/switch.s)及 [IA 汇编](../../platforms/ia32/boot.s)另计。符号与构建依赖分别查 [linked.csv](../../results/foundation/r37/linked.csv) 和 [baseline.json](../../results/foundation/r37/baseline.json)。

| 键与入口 | 安全决策 → 机器操作 | 目前必须审查的事实与维护者 | 替换后仍需复核 |
|---|---|---|---|
| arena，ARM stack_tops | 初始化静态空间 → 创建可变切片并按偏移建栈 | ARM Space、[Heap](../../src/storage/heap.rs)、[布局](../../board.ld)保证独占、长度、对齐、无重叠且切片在启用 PSP 前结束 | SLOT/COUNT、头部尺寸或分配算法变化须重验布局 |
| heap，kmalloc / kfree / GlobalAlloc | 账本授予 → 基址加偏移，释放按起始地址查回 | [Book](../../src/storage/memory.rs)、[Buddy 适配](../../platforms/shared/buddy.rs)和调用者承担布局、互斥、存活、原地址归还与不展开 | 更换账本需复核 take、put、release_offset；CheckedBook 只保护选定路径 |
| lock，堆 locked | 保存屏蔽状态 → 借用静态 STATE → 恢复 | 端口负责屏蔽与原值恢复，闭包不得嵌套重借，NMI/故障不分配，panic 不返回 | 更换回调或可分配策略需复核重入和中止 |
| frame，boot/setup、handle/route、frame | 恢复目标 → 构造裸帧、获取全局独占状态 | [Task ABI](../../src/tasks/task.rs)、[范围](../../src/system/port.rs)、[适配器](../../platforms/shared/lifecycle.rs)、[controller](../../src/tasks/controller.rs#L389)共同承担已初始化、SP 归属、唯一激活、合法入口和最后访问 | 新队列、控制器或终结器必须追到 init、resume、route、release 及汇编返回 |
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
