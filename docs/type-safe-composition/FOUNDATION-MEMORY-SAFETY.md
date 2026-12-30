# 可信机器底座的内存安全不变量与接口审查

**审查基线**　`research/type-safe-composition` 的 [P25 · 586007ed](https://github.com/le-monde-bleu/tinkertoy-rs/tree/586007ed703a7c344cd02f339c569b4812b9b498)。范围为单核 ARMv7-M 与 IA-32 裸机、静态任务栈、当前受控组装。本文补充[安全不变量台账](INVARIANTS.md)，MS 编号只用于本次按内存安全目标重排的检查项。原台账保留各阶段的历史结论。

**判断**　P25 已把构造机器帧、选择实际恢复地址、访问硬件等权限收进 `tt-startup`。在现有配方下，可以逐项说明底座怎样检查上层决策。要把内存安全责任完全收进这个 crate，还需要封闭三项关键前提。所有栈在第一次越界写入之前得到保护，机器状态在所有入口始终只有一个可变访问者，复用之前上一实例的有效访问已经结束。现阶段应称为**带有显式安全不变量、依赖已列信任前提的轻量机器底座**。

## 1. 从目标推导审查范围

以 Gateway 为例。调度器选择读者，机器底座恢复它的执行上下文，UART（通用异步收发器）将字节交给接收服务。调度策略选错一个仍合法的读者，可能引起业务错序。若策略能让处理器从任意地址恢复，影响就扩大到整个内核的内存安全。**划分权限的依据是错误决策最终能触及哪种资源。**

### 1.1 两层目标

- **当前验收目标 G1**　给定受审查的启动、链接和服务接线，底座在每条受支持的执行路径上，只对有效且属于当前操作的存储进行访问。对外提供的安全接口维持 Rust 引用和对象的有效性，包含切换、失败和回收路径。
- **长期健全性目标 G2**　对任何经允许接口接入的 Safe Rust 调用者，即使其返回不合理决策、重复操作、丢弃凭证或拒绝进展，也不能通过安全调用引发未定义行为（undefined behavior，UB）。应明确支持的构建环境，不能把“上层自觉遵守未写进安全接口的内存安全前提”作为 G2 的依据。参考 [Rust Reference 对 soundness 的定义](https://doc.rust-lang.org/reference/behavior-considered-undefined.html)。

可信计算基（Trusted Computing Base，TCB）按**必须正确才能维护内存安全的代码和环境**划分。敏感操作集中在一个 crate 只能说明源码边界。若上层必须按特定顺序调用才能维持某个底层引用的有效性，这项上层行为仍在实际信任范围内。相反，若违反协议只会丢消息、返回错误或永久占槽，该义务属于功能正确性或可用性。本文不主张进程隔离、地址保密、实时性、无死锁或任意外设安全。

### 1.2 从一次真实访存倒推

对每次底座读、写、创建引用或恢复执行，都要依次回答下列问题。最后一项把跨调用时间和硬件行为纳入同一次推导。

|必要条件|需要解释的问题|本项目对应义务|
|---|---|---|
|空间有效|这段内存由谁保留，大小、对齐和上下界可靠吗？|MS01、MS03、MS04、MS07|
|值与引用有效|对象已经初始化吗，保存的位模式、指针来源、别名和存活期能支持这次操作吗？|MS02、MS04、MS05、MS07|
|权限有效|谁能决定写地址、恢复地址或改变设备状态？|MS01、MS05、MS06、MS08|
|时间有效|中断、嵌套、挂起、重启或设备操作会使上述事实提前失效吗？|MS02、MS06、MS09、MS10、MS11|
|失败仍受控|拒绝、停机或丢失证据后，下一次访问还会使用不成立的前提吗？|MS09、MS10、MS12|

一个范围谓词只回答空间问题。把整数还原成指针或切片时，还要说明其真实来源、初始化、同一存储对象、访问期间不被冲突写入等事实。参见 [Rust 切片构造的安全前提](https://doc.rust-lang.org/core/slice/fn.from_raw_parts.html)。

## 2. Asterinas 的方法及适用范围

**【原文陈述】** Yuke Peng 等，[*ASTERINAS: A Linux ABI-Compatible, Rust-Based Framekernel OS with a Small and Sound TCB*](https://www.usenix.org/conference/atc25/presentation/peng-yuke)，USENIX ATC 2025。[正文 §3、图 2，印刷页 310–311](https://www.usenix.org/system/files/atc25-peng-yuke.pdf#page=5) 以能否破坏内存安全区分敏感与非敏感资源。受保护的操作系统框架 OSTD 持有敏感资源，允许上层注入策略，最后由框架检查策略结果。编译器、核心库、引导和有关硬件同样属于论证前提。

下表第一列转述论文 [§4.2–4.3，页 312](https://www.usenix.org/system/files/atc25-peng-yuke.pdf#page=7) 和 [§4.4，页 313–314](https://www.usenix.org/system/files/atc25-peng-yuke.pdf#page=8)。第二列为**本地源码观察**，采用 Asterinas 本地 `main` 对象 `5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a`，通过 `git show` 读取，不使用当前 LibOS 工作树的改动。此快照与论文实验版本分开引用。第三列为**【我的分析／推断】**。

|论文不变量|OSTD 代码如何落实或体现同一原则|P25 的对应范围|
|---|---|---|
|Inv. 1 新页帧或页段来自未使用内存|[Frame::from_unused](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/frame/mod.rs#L121) 交给 [MetaSlot](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/frame/meta.rs#L233-L251) 原子认领，释放完成后才重新标记未用|无物理页授予。用唯一静态区、互斥栈窗口和休眠槽位维护类似前提，见 MS01、MS09。两种“帧”分别指物理页和执行上下文|
|Inv. 2 客户不能篡改内核 CPU 状态|[x86 UserContext::set_rflags](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/arch/x86/cpu/context/mod.rs#L350-L357) 只修改允许的标志位|上层传动作和槽号，底座选真实栈指针，见 MS05–06|
|Inv. 3 外设不能篡改内核 CPU 状态|[x86 中断重映射](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/arch/x86/iommu/interrupt_remapping/mod.rs#L45-L69) 包含可用性检查和初始化路径|依赖可信中断控制器和已知中断源，无任意外设隔离保证，见 MS02、MS08|
|Inv. 4 客户不能篡改敏感内存|论文讨论栈保护页和编译期单帧大小约束。[KernelStack](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/task/kernel_stack.rs#L55-L85) 为两端保护区域预留虚拟空间，只映射中间栈页|静态分区与帧窗口已有，连续运行时的写前保护尚待完成，见 MS03–04|
|Inv. 5 用户程序不能篡改敏感内存|[用户页映射入口](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/vm_space.rs#L373-L378) 接收无类型页帧 UFrame|本项目无独立用户地址空间。任务栈分区不提供用户态隔离|
|Inv. 6 外设不能篡改敏感内存|[DmaStream::map](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/dma/dma_stream.rs#L172) 接收 USegment，[重映射路径](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/dma/util.rs#L273-L299) 受平台条件约束|当前串口由 CPU 读写。直接内存访问（DMA）设备在范围外，见 MS11|
|Inv. 7 客户不能篡改敏感 I/O 区域或端口|[IoMem](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/io/io_mem/mod.rs#L39-L51) 区分敏感类型，[公开取得路径](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/io/io_mem/mod.rs#L213-L237) 返回非敏感对象。[IoPort](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/io/io_port/mod.rs#L141-L169) 支持保留端口声明|封闭寄存器集合及短期读取回调，见 MS08|
|Inv. 8 一个任务至多在一个 CPU 上执行|[Scheduler 安全约定](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/task/scheduler/mod.rs#L56-L65) 和 [切换前后操作](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/task/processor.rs#L93-L135) 用原子字段占用和释放任务。另见[本地中断守卫](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/irq/guard.rs#L31-L90)|单核仍需防止重入及恢复错误实例，见 MS02、MS05、MS09|
|Inv. 9 槽和派生对象不能比所属 Slab 活得更久|[Slab 元数据释放](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/heap/slab.rs#L47-L53) 要求没有未归还槽位|无通用裸机堆。可借鉴“最后访问结束才允许复用”，见 MS09–10|
|Inv. 10 槽的大小与对齐必须满足对象要求|[堆适配层](https://github.com/le-monde-bleu/asterinas/blob/5b86e0fe3d03c020c0d80cb2f06a4184078aaf6a/ostd/src/mm/heap/mod.rs#L101-L125) 检查实际槽和请求布局。论文以 HeapSlot::into_box 说明，快照中的校验位置有差异|当前按状态类型和平台帧布局保留静态空间，见 MS01、MS04|

**【实验／图表证据】** [论文 §6.3、表 10、图 9，页 318–319](https://www.usenix.org/system/files/atc25-peng-yuke.pdf#page=13) 报告了 134 个单元测试及 KernMiri 对受测模块的覆盖情况，并讨论发现的未定义行为。覆盖到某个 unsafe 块与验证该块所有输入和交错是两种不同的证据。下文不会把这些数据算作本项目的验证结果。

## 3. P25 的权限边界与逐项审查

**【我的分析／推断】** 以下按真实权限划分。**局部强制**指给定入口前提后，类型、构建或运行检查直接约束该操作。**条件成立**指还需要平台或受信接线满足时序条件。**待闭合**指目标所要求的保护仍不能由现有机制推出。**范围外**指引入相应硬件或执行模型前不纳入结论。状态针对单项义务，不是风险分数。

|角色|持有的权限|仍需承担的责任|
|---|---|---|
|机器底座 `tt-startup`|机器状态、真实栈窗口、已保存栈指针、陷阱解码和寄存器访问|维持机器级内存安全前提，校验策略返回的动作|
|系统接线 `Startup / Config / Policy`|配置任务、入口、栈预算和设备，决定操作次序和服务授权|当前信任其遵守入口阶段、资源静止和栈预算。策略可选择合法的函数入口，不能自行提交待恢复的机器帧|
|通用构件与应用|调度候选、受限回调、消息或只读视图|按所选接口维持资源协议。当前应用依赖边界比可自定义的系统配方更窄|
|构建与平台环境|生成机器码、装载和摆放段、触发异常、执行指令|工具链、核心库、链接脚本、启动环境及平台行为按目标约定工作|

**与已有台账及源码的对应关系**

|检查项|历史记录（按阶段区分同号项）|本次拆分理由|
|---|---|---|
|MS01–03|P2/F2、P2/F4、P9.6/F5|把“区间划分正确”“初始化和访问串行”“运行时永不写出界”分开|
|MS04–07|P2/F1、P2/F3、P9.5/F4、P10/F10|分开审查帧解释、槽位选择、嵌套返回、参数存取|
|MS08、MS11|P13 设备权限、P23 接收分派|分开审查软件能调用的设备操作与设备实际能写入的内存|
|MS09–10|P14 回收、P20/S2、P21/S2、P22 借用、P24 接线|区分帧已失效、实例已撤销、槽位已归还和借用已结束|
|MS12|P25 正式路径和验收探针|区分运行时必须执行的保护与测试专用观察|

[底座库根](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L1-L5) 默认拒绝 unsafe，只有[私有 port 子树](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L208-L214) 局部放开。启动宏在上层生成类型和函数引用，实际汇编绑定在底座内。对 `tt-startup` 的审查须包含其 Safe Rust 辅助函数，它们参与计算真实访存范围。还须单列[IA-32 汇编内存原语](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/boot.s#L76-L130)。`bcmp`、`memcpy`、`memmove` 和 `memset` 使用调用者提供的有效区间，须遵守各自的重叠、寄存器保存和方向标志约定。它们依赖编译器和底层调用者，不经过任务系统调用的窗口检查。建议纳入 B1 的目标端原语一致性检查。

### 3.1 静态空间、初始化和栈容量

#### MS01　每个机器对象都有唯一、对齐且不重叠的保留区 · 局部强制

- **推导**　首次构造 `Machine`、写入任务帧之前，存储必须足够大，任务区必须与机器状态和内核栈分离。零堆分配不能替代这一步。
- **实现**　[布局表](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L142-L171) 要求任务数非零，单栈 512–65536 B、16 B 整倍数，逐项检查总长度溢出。分配和窗口查询共用同一前缀表。若前缀为 `e[i]`，`e[-1]=0`，区首为 `A`，则第 i 个可用区为 `[A+e[i−1]+GAP, A+e[i])`。相邻窗口不重叠的结论要求整个区能在目标地址空间中表示。
- **边界**　[安装与绑定](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L13-L67) 用具体类型的大小、对齐和布局生成状态区、栈区及唯一符号。[构建脚本](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/link.rs#L5-L26) 选择目标和校验参数。[ARM 链接脚本](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/board.ld#L1-L22) 为主栈指针 MSP 保留 2 KiB。[IA-32 链接脚本](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/link.ld#L1-L9) 合并静态段，[汇编](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/boot.s#L131-L155) 另留启动和内核栈。链接结果与真实可写内存、装载地址一致仍是平台前提。任意代码自行构造的 `Window` 数值不能授权一次真实访存。

#### MS02　机器状态只初始化一次，任一时刻只允许一个活动的可变访问者 · 条件成立

- **推导**　[initialize / interrupt](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L140-L203) 在原始地址上写入状态，再经 `assume_init_mut` 取得独占引用。必须保证先初始化、从不重复初始化、访问期间相同状态不被另一入口再次可变借用。
- **实现**　初始化构造初始帧并写入状态，随后使能所选源。ARM 依靠[复位和异常入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/switch.s#L5-L54) 区分初始 MSP 和任务进程栈指针 PSP，[同优先级配置约定](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/mod.rs#L123-L138) 约束常规来源。IA-32 依靠[启动和入口汇编](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/boot.s#L4-L81) 及[中断表配置](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/pc.rs#L19-L60) 组织切换和屏蔽。
- **边界**　单核仅排除了另一颗 CPU 同时运行。还要逐项说明初始化、`boot/greet`、`handle/committed`、故障和退出期间允许哪些入口。当前 `Policy` 与任务代码共享语言可见的部分函数，回调遵守执行阶段约定仍计入信任。逻辑事件嵌套与硬件中断重入分开审查。

#### MS03　任务栈、启动栈和内核栈在写入前均有足够空间 · 待闭合

- **推导**　每次普通函数、硬件异常、软件保存和嵌套处理的写入都必须在本栈范围内。按配置给每个任务分配足够容纳首帧的空间，只满足初始条件。
- **实现与边界**　[ARM 异常入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/switch.s#L32-L54) 在调用 Rust 前已有异常帧及寄存器保存，[IA-32 入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/boot.s#L44-L81) 同样先有中断现场和 `pushad`。Rust 的 `region.frame(sp)` 在这些动作之后检查。ARM 的 16 B 间隔、链接保留、填色和活动栈跟踪均能提供布局或测量证据，均不能拦截所有越界写。默认栈大小也不是上界证明。
- **当前要求**　逐配方信任调用深度、栈上局部量、异常余量和底座回调开销。包括启动与故障输出。没有经过约束的任意 Safe Rust 程序不在此结论内。

### 3.2 机器帧和控制转移

#### MS04　只把有效的机器现场解释为平台帧 · 局部强制，值有效性依赖平台

- **推导**　解引用前需满足范围、对齐、初始化、访问独占与应用二进制接口（ABI）布局。形式上，设窗口为 `[b,e)`、帧长 F、对齐 a，则 `F>0`、`a` 为 2 的幂、`sp % a = 0` 且 `b ≤ sp ≤ e−F`。
- **实现**　[Window::frame](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L8-L30) 先排除无效长度、对齐和地址溢出，再比较相对位置。[ARM 帧](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/mod.rs#L8-L37) 使用 16 个 32 位字、8 B 对齐。[IA-32 帧](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/mod.rs#L8-L25) 使用 11 个 32 位字、4 B 对齐，并在[构造入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/mod.rs#L48-L61) 安排调用栈对齐。新帧先检查再写，已有帧先检查再解码。
- **边界**　仍信任汇编、硬件自动保存格式、寄存器约定、指令集选项及返回路径一致。范围正确不能证明内容确由本次陷阱保存。架构和帧结构要配套变更。

#### MS05　调度策略只能提出候选，只有底座决定实际恢复位置 · 局部强制

- **推导**　任务编号不等于恢复地址。切换需要先验证当前帧，再核验目标槽位的真实保存记录。拒绝目标时不能把它设为当前任务。
- **实现**　[Context 与 Action](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L35-L66) 暴露编号、相对位置、短借用以及动作。上层通过 `Action::Run(next, value)` 选槽。[Frames::select](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L176-L206) 对同槽沿用已检查的现场，对异槽检查范围、非零保存值和目标窗口，成功才保存旧现场并改当前槽。[底座提交](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L264-L285) 从内部记录取回恢复位置，通常把结果写回原调用者。
- **边界**　`Context.current` 来自底座。调度器自身的就绪、阻塞、实例代次和服务授权由受检构件或配方维护。保存地址正确不代表任务逻辑上有资格运行。切换选择的提交规则也不代表整个策略回调自动回滚。

#### MS06　嵌套事件只能按受控顺序恢复最近的父帧 · 局部强制

- **推导**　新处理器不能覆盖仍需恢复的父现场，返回不能跳过仍存活的父层。
- **实现**　[Parents](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L68-L92) 私有定长保存父帧，后进先出并消费记录。[静态约束](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L127-L133) 要求非零嵌套深度只配单槽。[Enter / Return](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L204-L229) 在父帧之下构造新帧，只允许经服务返回，复核父帧方向与窗口。兄弟处理器沿用保留的父现场。入口是带 ABI 的 `Handler` 函数，实际栈位置由底座构造。
- **边界**　容量只约束记录个数。每层可用字节和即将放弃的处理器是否仍有外部访问，分别归 MS03、MS09。事件处理顺序的业务正确性留给事件配方。

### 3.3 参数、设备与回收

#### MS07　跨陷阱传参只读写本次调用允许的区域 · 条件成立

- **推导**　底座必须区分普通标量和真实指针。参数与发送区须在本任务保存帧之上，满足 `addr ≥ sp+F` 且 `checked_add(addr,len) ≤ e`，读写双方还要对有效期和别名达成一致。
- **实现**　[Device::call、invoke 与 write](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L68-L112) 对外部服务号保留 0–15，普通调用只交付标量。发送经内部 4 号服务，把至多 32 B 的一片复制到本次调用栈的已初始化数组。[ARM decode / finish](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/mod.rs#L38-L82) 分别核验游标、参数和发送区。[IA-32 decode / finish](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/mod.rs#L62-L108) 核验参数数组和发送区。结果写入原调用帧的约定寄存器。
- **边界**　从 ABI 恢复指针还依赖原对象存活、参数与真实位宽一致、同步发送结束前无冲突修改、没有跨返回保存该地址。窗口校验不能单独证实这些属性。上层接收零拷贝与这条发送路径相互独立。

#### MS08　敏感寄存器和中断配置只经底座内部的受控操作访问 · 局部强制

- **推导**　若调用者可随意指定物理地址、I/O 端口或中断入口，语言层的引用约束无法独立覆盖硬件副作用。
- **实现**　[ARM 私有寄存器集合](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/mod.rs#L83-L138) 配合易失访问，[IA-32 私有平台模块](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/pc.rs#L1-L60) 执行端口操作。上层配置 RX 和 TIMER，`Context.read` 只在本次回调借用，RX 关闭时返回 `None`。启动 `greet` 另有发送回调，任务态 `write` 可共享。
- **边界**　信任板级寄存器地址、位宽、顺序和设备行为。易失操作不等于线程同步。`Device` 私有构造不等于所有服务都按任务授权，`greet` 还可观察栈区基址。系统策略负责逻辑访问控制，底座没有提供地址保密或通用设备隔离。

#### MS09　旧执行实例停止占用机器现场后，才能授予下一实例 · 条件成立

- **推导**　从就绪集合删除任务、停止执行、使保存帧失效、所有外部访问终止和资源归还是不同事实。仅以“不再就绪”为依据，无法推出栈可以重新初始化。
- **底座**　[Retire / Discard / Restart](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L229-L285) 区分当前实例退出、挂起实例丢弃和重建。Retire 要求服务入口和不同目标，选好恢复对象后清掉旧记录。Discard 排除槽 0、当前槽和目标槽并要求原来存在保存记录。Restart 要求非当前的休眠工作槽、目标编号有效且无父帧。写入新帧或清零旧记录后同步调用 [committed](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L112-L132)。
- **接线**　[Workers](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/composition/src/machine/workers.rs#L41-L116) 先撤销成员，收到匹配阶段的失效回执后进入 Quiescent，只有同一成员能取回一次资源。缺少回执继续保留。[Lifecycle](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/systems/lifecycle/src/main.rs#L19-L81) 用两槽和一个 `u32` 值演示协议。对应的是静态栈实例复用与逻辑资源归还，没有释放物理栈页。
- **证据粒度**　`FrameCommit` 借用私有记录，只能观察槽号和初始化状态。其本身没有携带完整资源域与代次。实例身份来自 `Workers` 的账本和当前配方的一对一转交。自定义 `Policy` 可直接产生动作，底座依靠接线确认旧实例已静止。无其他仍可访问旧栈的引用或异步写者，是进一步扩大替换范围前必须说明的前提。

#### MS10　共享缓冲的有效访问期与复用期分离 · 受检上层路径强制

- **推导**　若写者仍持有可用写权，或读视图仍在使用，槽位不能当作另一代资源交出去。该义务和栈回收共用“最后访问”原则，但证据由不同对象提供。
- **实现**　[Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/systems/gateway/src/main.rs#L71-L120) 通过[接收服务](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/modules/src/services/requests.rs#L77-L135) 绑定调用者、按计数填满后发布。[池](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/modules/src/services/pool.rs#L22-L182) 用活槽身份、非回绕代次和原子状态核验。票据可以复制，写权与完成凭证受限。发布使用 Release，接收以 Acquire 观察 READY。`with_frame` 只允许回调按值读字节，返回结果不能借用本次视图。回调返回才释放。复制交付复用该检查。
- **边界**　[可取消通道](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/modules/src/services/full.rs#L342-L411) 另分取消和归还确认，Gateway 的固定读者不承担这套完整协议。池内是原子字节，读到错误代次首先是协议错误，不能据此直接判定 Rust UB。若未来改为直接借用原始内存或硬件写入，真实独占期将直接成为底层内存安全条件。此时须重新审查，不能沿用当前结论。

#### MS11　底座以外的写入者不能改变敏感状态 · 平台前提，任意 DMA 在范围外

- **推导**　Rust 借用约束仅能约束受控软件访问。外部写者必须要么被排除，要么只能访问其明确获准的区域和时间段。
- **现状**　两个目标通过 [ARM 字节读取](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/mod.rs#L83-L87) 和 [IA-32 端口读取](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/mod.rs#L28-L33) 把值交给 CPU 写者。没有把池地址交给设备的硬件传输路径。信任仿真平台、固件与外围设备不会改写栈、机器状态、代码或中断控制结构。
- **边界**　若移植引入 DMA，须另行规定哪些区允许设备访问、谁建立映射、何时完成同步和撤权、停止凭证由谁签发。普通请求取消、CPU 原子发布、`FrameCommit` 均不能代替设备完成归还。

#### MS12　失败时不得带着无效的机器状态继续执行 · 条件成立

- **推导**　范围检查和身份检查必须在发布版仍有效。机器前提不成立时不得沿用未经核验的地址。可恢复的服务拒绝与不可恢复的机器错误需要不同处理。
- **实现**　[require](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/port.rs#L116-L122) 对关键条件失败走平台 fatal。ARM 对部分参数错误拒绝服务，IA-32 对部分 ABI 违约停止。两端的 [ARM 故障路径](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/arm/mod.rs#L158-L175) 与 [IA-32 故障路径](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/ia32/pc.rs#L62-L82) 不返回到正常调用点。[release](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/Cargo.toml) 采用 abort。P25 将额外验收操作置于 `acceptance` 下，正常路径仍执行回收、确认和必要拒绝。
- **边界**　不返回只保证该控制路径不继续，不能据此推导全机静止、日志必达、设备停写或所有状态回滚。故障入口本身仍需要可用的执行空间与明确的中断状态。依赖“失败后一定运行析构函数”无法构成这里的回收证明。

## 4. 如何检查这些不变量能否连成一条论证

### 4.1 按状态转换检查

下表是**应当逐步维持的条件**。每一步都要接住前一步建立的事实。进入 Rust 之前的硬件写入和从 Rust 返回后的汇编恢复，也在审查范围内。

|转换|前置事实|完成后必须成立|未由该步骤建立的事实|
|---|---|---|---|
|装载 → 初始化|静态区互斥、硬件入口受控|机器对象有效，启动帧已建，延迟槽未发布|后续运行的最大栈深|
|运行 → 陷阱|当前实例独占其栈，尚有保存空间|现场属于当前窗口，只有一个活动底座入口|硬件第一次写入之前有余量的证明|
|解码 → 策略|参数可读、现场仍存活|只交付标量、相对位置和限定期操作|业务授权、调度公平性|
|策略 → 恢复|当前帧仍有效，候选未获恢复权|同槽继续或从内部记录选择经核验的目标，返回值写给正确调用者|队列成员资格和任务语义|
|退出 → 复用|旧实例停止被提名，外部访问已结束或仍阻止复用|机器记录失效、匹配回执已交付，才可归还资源并重建|DMA 停写、任意接线的代次匹配|
|拒绝或不可恢复错误|请求不符合前提|拒绝且不授予新权限，或终止正常恢复|进展性、故障后整个设备静止|

### 4.2 两条端到端证据链

1. **Lifecycle 的栈实例**。保留工作槽 → Restart 建帧 → `FrameCommit(initialized=true)` → 允许发布成员 → 选择运行 → 撤销成员 → Retire 或 Discard 使记录失效 → `FrameCommit(initialized=false)` → 允许匹配成员回收。两个回执都由底座产生。前者证明机器记录已建立，后者证明指定槽的保存记录已失效。业务层的实例匹配由 `Workers` 维持。
2. **Gateway 的批量借用**。调用者来自当前机器槽 → [接收分派](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/composition/src/machine.rs#L54-L86) → 写者按槽位和代次获授 → 填满并发布 → 只读回调 → 返回下一代空闲。底座只提供调用者和字节读取，授权与发布在服务层，输入视图由池限制。输出重新经过 MS07。这里没有必要把整个缓冲池搬进底座。

**设计准则**　只有真实地址、实际恢复点、硬件入口和最终访存权限等事实必须由能观察它们的一方确认。合法但不合业务预期的动作优先由上层拒绝。若换掉某个上层构件就会让一条原始指针操作失去安全前提，应把该前提收回底座检查，或将对应接线明确列入可信范围。

## 5. P25 证据及其适用范围

**【项目归档复核】** 本次读取源码与已有记录，未重新运行模拟器、Miri 或论文实验。以下计数分别按配置、检查项和测试用例报告，不合并成一个“安全覆盖率”。

|记录|可复核的事实|对应义务与局限|
|---|---|---|
|[主机记录](../../experiments/p25/results/host.json) 与[底座单测](https://github.com/le-monde-bleu/tinkertoy-rs/blob/586007ed703a7c344cd02f339c569b4812b9b498/foundation/common/lib.rs#L215-L273)|77 个测试名，含 `geometry`、`rejects_invalid_windows_and_payload_overflow`、`nesting`、`checked_handoff`、`reuse`|MS01、04–06、09。检验数值谓词和模型状态，不执行真正的异常压栈|
|[正式版](../../experiments/p25/results/release.json)、[验收版](../../experiments/p25/results/acceptance.json)、[断言位置](../../experiments/p25/results/sites.csv)|20 条正式配置记录、10 条验收配置记录。Lifecycle 的正常路径仍实际调用 reclaim，提前、重复和旧成员探针由验收开关控制|MS09、12。负例与实际运行路径必须分别核对|
|[Miri](../../experiments/p25/results/miri.txt)、[替换记录](../../experiments/p25/results/swaps.json)|13 项定向宿主测试，14 条替换及混合运行记录|MS08、10 的部分接线与协议。宿主解释器未覆盖底座汇编、真实设备或全部交错|
|[展开与可达行](../../experiments/p25/results/boundary.json)、[统计方法](../../experiments/p1011/README.md)|每端 10 个正式镜像，展开敏感模式只命中 `tt-startup`，ARM 29、IA-32 37。按该归档的检查未发现所查堆分配入口|可审计源码集中性。命中数含汇编、属性等，不能当作 unsafe 行数。真实信任还包括汇编、链接、环境以及未闭合的接线义务|
|[P20 机器验证](../../experiments/p20/results/machine.json)、[P13 设备](../../experiments/p13/README.md)、[P14 回收](../../experiments/p14/README.md)|历史寄存器探针、设备接线与最后访问验证。P25 的 foundation 最后一次源码变更在 P14|MS02、04–09。历史配方和编译产物不能等同于 P25 重跑。平台、工具链、回调和栈布局变更时须复验|

以[资源表](../../experiments/p25/results/resources.csv)和展开记录交叉核对。下表的“可信可达行”是带源码调试位置的中间表示映射到 `tt-startup` 后的去重行数，未计入所有汇编和构建前提。“栈区”是任务静态保留量，含 ARM 每槽 16 B 间隔，不含独立的内核或启动栈。

|P25 配方|ARM 可信可达行|IA-32 可信可达行|ARM / IA-32 栈区（B）|说明|
|---|---:|---:|---:|---|
|Gateway 逐字|70|69|4160 / 16384|没有批量池|
|Gateway 批量借用、批量复制（各自）|70|69|4160 / 16384|各有 108 B 静态池，交付变化留在上层|
|Lifecycle|88|85|2080 / 8192|包含延迟建帧和退出回执路径|

不能把单镜像行数读作整个 crate 代码量，也不能据此推断契约安全性。可沿 [P25 审计工具](../../experiments/p25/README.md) 查证统计边界。正式侧不应因移除验收探针而删去对运行必需的判断或状态转换。

## 6. 证据边界、尚需信任的前提及改进方案

**【我的分析／推断】** 下列事项按对 G2 的影响排序。它们是设计义务与验收建议，未实施。优先让当前支持范围可检验，不为对齐 OSTD 引入无关的通用堆、用户态或多核机制。

### 6.1 必须写进当前结论的前提

|当前信任项|改变什么会使证据失效|责任方|
|---|---|---|
|构建来源可控，包含目标参数、依赖、工具链、编译器内建函数和唯一启动映像|引入新 crate、过程宏、外部链接对象、自定义启动或构建脚本|构建与发布者|
|装载、CPU 保存格式、中断优先级与底座配置一致，无不受控设备写入|更换开发板、异常配置、指令集、固件、DMA 路径|机器移植维护者|
|栈容量覆盖所有合法执行，所有访问机器状态的入口串行化|更换策略或回调、增加嵌套、改变编译优化及中断源|底座与系统接线共同承担|
|受检路径保持实例身份、停止旧访问并正确转交回执|直接实现原始 Policy、更换释放策略、引入外借或延迟处理|系统接线与资源所有者|

### 6.2 改进优先级及最小验收

|优先级与对应义务|改进方案|何时可收紧信任前提|
|---|---|---|
|**A1 栈写前保护** MS01、03、04、12|按任务、启动、内核、故障栈分别列预算。为每个目标记录普通调用、最大嵌套、异常硬件现场、汇编保存及保留余量。能界定调用图的配方采用构建期上界检查，未知间接调用或递归明确标为未证。若目标提供可用的栈限、内存保护单元或分页，评估保护区域、跨越保护区的大栈帧、切换开销和独立故障栈|逐目标提供可复核的保守上界，或在支持硬件上证明写入前阻止越界且故障处理可独立运行。缺少保护的移植保留“栈容量受信”标记。仅测水位不放行|
|**A2 串行入口和引用独占** MS02、06、07、12|列出 reset、任务、陷阱、回调、停机的允许入口矩阵。将任务态操作与陷阱内操作分开，只把该阶段需要的短借用交给回调。若引入入口占用检查，必须在创建机器可变引用前完成。把汇编切栈和状态恢复也纳入矩阵|逐平台核对优先级、屏蔽状态、非屏蔽来源、初始化先后和故障路径。每条允许边有唯一持有者，每条禁止边在相关引用产生前被排除，或列为明确平台假设|
|**A3 实例终止与复用** MS05、09、10|保留底座最小机器槽记录。若开放多控制器或延迟回执，才考虑把域与代次绑定到不可伪造的提交凭证。对复用同时要求成员撤销、帧失效、相关外借归还。让替换策略只提名，由持有真实状态的一方提交|用同一生命周期模型覆盖当前退出、挂起丢弃、重启、过期及缺失回执。验收要求未满足任何一项就不复用，满足后只归还一次。若允许任意原始策略，须另证其无法绕开必要保护|
|**B1 ABI 与失败路径** MS04、07、12|对帧大小、字段偏移、栈对齐等增加静态核对。为每个原始指针转换记录来源、长度、初始化、独占期和终止点。把无效参数拒绝与机器故障停机的语义写进平台契约|两端正式配置核对布局与寄存器往返，覆盖零长、边界值、分片和跨任务返回。明确最小故障路径在剩余栈与中断状态下的可行性|
|**B2 构建闭包与回归** MS01、08、12|保持上层禁止 unsafe，核对正常依赖、宏展开、链接输入、关键节和目标参数，并单列汇编及构建脚本。源码边界变化才扩大回归|每个正式镜像可追到固定版本、构建参数和证据。仅改消息解析时重验接口和栈预算，修改陷阱 ABI 时两端重新验证|
|**C 扩展触发** MS08、11|DMA、用户映射、多核、向上层授予真实内存区域分别建立新义务，按需引入停写、映射撤销、跨核唯一执行或分配布局检查|相关能力启用前独立审查。当前没有该能力不计作安全验证通过|

### 6.3 现阶段可用于论文的表述

> 在两个单核裸机目标和受控系统配方下，框架将机器上下文、栈布局及硬件访问集中到独立的可信机器底座。上层通过受限接口提交决策，底座校验当前及目标机器帧，并通过同步回执支持工作槽的安全复用。该结论依赖既定栈容量、串行入口和资源静止条件。跨构件协议另行维护请求身份、写权和交付顺序。

当前最有价值的下一步是先完成 A1–A3 的**逐项证据闭合**。如果目标仍是支持已审查配方，可将不具备硬件强制能力的平台明确列为条件支持。若目标升级为任意 Safe Rust 客户端的健全性，就需要让每一个影响底层访存有效性的上层前提由类型、底座检查或明确可执行的构建约束维持。测试覆盖、零新增 unsafe 和上层源码单向依赖都不能单独替代这项论证。
