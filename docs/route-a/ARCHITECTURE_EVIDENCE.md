# 路线 A｜四类架构的论文与源码证据

[研究判断与后续方案](ARCHITECTURE_STUDY.md) · [已有文献阅读索引](文献阅读索引.md) · [原实验](../ROUTE_INFERENCE.md)

检索和代码核验截止 2026-12-21。以 2022–2026 年 SOSP、OSDI、USENIX ATC、PPoPP 等工作为主，回溯直接提出问题的经典系统及原始协议。按组件组装、接口兼容、驱动撤销、异步取消、资源回收、类型身份、协议验证及规范与实现一致性查找。以下按架构分组，同一系统的论文和后续代码分开解释。属于定向补证，未穷举所有刊会，不能证明某项设计首创。

判读规则：论文给出设计动机、保证或评测。源码只证明所列版本中的具体路径。GitHub 远程文件按提交号重新读取并复核文件哈希，本地以固定源码树或提交为准。当前 HEAD 与发表时版本可能不同。没有复跑第三方系统或重现第三方历史缺陷。凡写“需要”或“不足以推出”的地方均指对本研究目标的适用条件，不等于发现原系统错误。

## 1  可组合操作系统

### Tinkertoy · TCAD / EMSOFT 2022

[论文 §I、表 I、§XI](https://www.seltzer.com/assets/publications/emsoft-tcad-2022.pdf) 将低端 MCU 的线程和事件需求分开，用 10 个模块及内部构件提供可选抽象。表 VI 三个内核的部署代码分别为 65、90、122 SLOC，含手写与混合实现，不能直接与我们统计的配置字段比较。表 VII–IX 分别比较镜像、活动栈、网关往返时间。作者的贡献包括分解、语言机制的运用和实证，提供了系统论文的写作参照。

[事件服务源码第 16–79 行](https://github.com/0xTinkertoy/Execution/blob/22df9e9ab55ab9e7d325504b614452e038280908/Sources/Execution/SimpleEventDriven/KernelServiceRoutines.hpp#L16-L79)中，TableBasedEventController 持有任务表，registerEvent 写处理函数，SyscallSendEvent 要求调度器有创建处理器，映射器按事件返回 Task 指针。[Actuator 启动代码](https://github.com/0xTinkertoy/Kernel-Actuator/blob/e1cfe22e68e9c7d54e6a49e8f83f5c69641f318d/Sources/Main.cpp#L127-L133)手动建立事件绑定。[本地源码固定方式](../../tools/reference.py)与所读事件文件内容已核对。

**边界。** 这些约束能检查调用所需能力。单靠返回 Task 指针的约束推不出映射器和调度器指向同一组资源。E1 是我们 Rust 接口的接线反例，不归因于 C++ 原实现。核对类型能表达什么比评价原系统“安全或不安全”更准确。

### TinyOS / nesC · PLDI 2003，Safe TinyOS · SenSys 2007

[nesC 论文](https://web.stanford.edu/class/archive/cs/cs240/cs240.1076/readings/nesc-pldi-2003.pdf)将双向命令、事件和静态接线结合，并分析中断并发下的数据竞争。[Safe TinyOS](https://users.cs.utah.edu/~regehr/papers/coop-sensys07.pdf)进一步利用注解、静态分析及动态检查，测量类型和内存安全的空间、执行代价。两者已经提供组合和按需检查的先例。

**直接反例。** [Send 接口](https://github.com/tinyos/tinyos-main/blob/a59dd13dde8192ee06c004bc90167213acec56ea/tos/interfaces/Send.nc#L58-L97)约定成功提交后再回调。[AMQueueImplP](https://github.com/tinyos/tinyos-main/blob/a59dd13dde8192ee06c004bc90167213acec56ea/tos/system/AMQueueImplP.nc#L145-L167)在取消时检查客户端编号、是否有包、消息地址。未发出的包通过取消任务处理，已经下发的请求委托底层 AMSend。完成路径先清槽，再尝试下一项，最后通知客户端。[底层回调](https://github.com/tinyos/tinyos-main/blob/a59dd13dde8192ee06c004bc90167213acec56ea/tos/system/AMQueueImplP.nc#L189-L205)还检查当前客户端和消息指针。源码注释记录了处理底层异常的历史动机，不提供发生频率。

队列可以集中持有发送状态，同时允许下层实现通过接口接入。消息指针相等依赖“在完成前不复用对象”等环境条件。若主动放宽这一条件，需另证旧通知如何失效。这是一个比只按槽号唤醒更强的基线。

### OSKit · SOSP 1997，Unikraft · EuroSys 2021

[OSKit](https://www.cs.cornell.edu/courses/cs614/2003sp/papers/FBB97.pdf)以通用接口、封装和胶合代码复用既有操作系统子系统，论文报告复用超过 23 万行代码。[Unikraft](https://arxiv.org/abs/2104.12721)把 OS 原语拆成微型库，利用可选 API 和实现构建专用系统，以 nginx、SQLite、Redis 等测量性能、启动及内存。这里用 Unikraft 代表 Library OS 设计分支，不能将其虚拟机性能直接移植到 MCU。

本地 Unikraft 提交 6b43e325 的 [uk_free](https://github.com/unikraft/unikraft/blob/6b43e325e9b0177d5b6d24852a34a90feeae95b2/lib/ukalloc/include/uk/alloc.h#L292-L310)显式接收分配器和对象。接口能选择实现，两种参数的签名本身未编码对象来自哪一个分配器。具体实现可以另做检查。OSKit 只用原文作历史参照。

## 2  安全嵌入式系统与实际设备协议

### Tock · SOSP 2025，资源交换、硬件接口与复用器

[论文 §3.3、§4.2、§5.4](https://tockos.org/assets/papers/2025-sosp-tock-decade.pdf)回顾早期 allow / subscribe 交出封装对象后，扩展能够保留旧引用，导致替换和撤销难以落实。新版改为内核持有、交换和受限临时访问，涉及核心循环与 ABI 迁移。[Grant 的 subscribe](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/kernel/src/grant.rs#L825-L888)及 [enter](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/kernel/src/grant.rs#L1248-L1278)可核对这一类边界。该回顾说明真实维护成本，不能用部署量推算错误率。

另一条更接近本研究的路径是 [Console 装配](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/boards/components/src/console.rs#L167-L185)。它创建虚拟 UART、注册收发客户端。下层设备可变，复用器持有上层请求状态。外层应用资源交换和内层设备取消属于不同层级的保证。

| 取证位置 | 源码中的行为 | 对上层的影响 |
|---|---|---|
| [Receive::receive_abort](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/kernel/src/hil/uart.rs#L262-L279) | Ok 表示无在途操作，不再回调。BUSY 表示取消已启动，稍后以 CANCEL 回调。FAIL 表示未成功取消，原接收完成后仍会回调 | 一个 Rust 返回值同时承载操作状态和未来回调承诺。不能统一解释为成功就立刻回收、出错就不再回调 |
| [STM32F4](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/chips/stm32f4xx/src/usart.rs#L740-L748) 与 [撤销过程](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/chips/stm32f4xx/src/usart.rs#L447-L477) | 非空闲时停接收，处理 DMA，取回部分缓冲并安排延后处理的分支，返回 BUSY | 设备停止和上层拿回缓冲发生在不同步骤 |
| [RP2040](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/chips/rp2040/src/uart.rs#L759-L770) | 非空闲时关闭接收中断、置 AbortRequested 并安排延后调用 | 同一上层契约可由不同机制履行 |
| [LowRISC](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/chips/lowrisc/src/uart.rs#L407-L409) | 该实现的 receive_abort 返回 FAIL | 调用者不能假定底层总能主动中止，也不能由 FAIL 推出永远没有回调 |
| [虚拟 UART 发起取消](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/capsules/core/src/virtualizers/virtual_uart.rs#L485-L492) 和 [完成分发](https://github.com/tock/tock/blob/ba12df589b0d1206b54658cfd5892a1aed03c66a/capsules/core/src/virtualizers/virtual_uart.rs#L127-L169) | 上层置 Aborting 并请求底层停止，完成时按各客户端状态分发，检查剩余长度及回调中重新发起的读 | 复用器承担“物理设备一次读与多个逻辑读”的转换。若需要严格取消时限，必须另核下层承诺 |

上述片段没有证明某一具体组合会出错。尤其是剩余长度为零与取消相遇的分支，须先确定协议允许哪一方优先，再检查可达交错。禁止把静态阅读写成实板故障。

### 两个独立工程对照

- [embedded-io-async 的 Read](https://github.com/rust-embedded/embedded-hal/blob/064381624f73abfa9090d1ee3d224e6f53f9690f/embedded-io-async/src/lib.rs#L49-L70)鼓励未完成操作取消后无读副作用，但允许直接 DMA 等实现例外。read_exact 明确可能已消费部分字节。[接口讨论 #719](https://github.com/rust-embedded/embedded-hal/issues/719)直接讨论是否应区分两种 trait。它证明契约差异存在，没有证明数据丢失必然发生。流位置不变、内存可复用、通知不迟到是三个不同的承诺。
- 本地 [Zephyr 版本表](../../experiments/tools/rtos_sources.py)对应的 [异步 UART 规范](https://github.com/zephyrproject-rtos/zephyr/blob/6ed0a3557f9bc6fc20c9381394579c4390a8c3bf/include/drivers/uart.h#L69-L81)在停用后允许先上报数据，再逐缓冲区释放，最后报告禁用。[nRF UARTE 实现](https://github.com/zephyrproject-rtos/zephyr/blob/6ed0a3557f9bc6fc20c9381394579c4390a8c3bf/drivers/serial/uart_nrfx_uarte.c#L1226-L1244)有当前与下一缓冲分别归还的分支。这条路径直接反驳“请求已取消等于所有缓冲已可复用”的简化。该历史版本与当前 Zephyr 不混用。

### Hubris、R3、RTIC

- [Hubris 重启规范](https://hubris.oxide.computer/reference/)与[身份比较](https://github.com/oxidecomputer/hubris/blob/cf1c0502ed3a6a2cc94643465a7434bd60998677/sys/kern/src/task.rs#L841-L859)在索引有效后比较任务代际，过期返回可恢复错误。[系统调用路径](https://github.com/oxidecomputer/hubris/blob/cf1c0502ed3a6a2cc94643465a7434bd60998677/sys/kern/src/syscalls.rs)将该检查用于对端及借出者等操作。解决重启前后实例区别。不能用一个任务代际字段单独判别同一任务两次等待。Hubris 完整 IPC 还有协议约束，R11 的 task 变体只是抽取该原则。
- [R3 工程](https://github.com/r3-os/r3)的 [Binding 创建与检查](https://github.com/r3-os/r3/blob/e7696aa1d66aa74a935b31bb894e1f274bcc4206/src/r3_core/src/bind.rs#L944-L960)和[排序器规则](https://github.com/r3-os/r3/blob/e7696aa1d66aa74a935b31bb894e1f274bcc4206/src/r3_core/src/bind/sorter.rs#L1-L37)已在配置时处理初始化顺序和借用冲突，说明装配期跨对象分析已有实际实现。初始化关系固定时优先采用这种方法。
- [RTIC 的 SRP 说明](https://rtic.rs/2/book/en/)与[宏分析](https://github.com/rtic-rs/rtic/blob/53f11348705fdba37a4bb4c31e8a6dfc6f21ca64/rtic-macros/src/syntax/analyze.rs#L76-L121)按共享资源和任务优先级检查无锁访问限制。可直接防止一类错误的并发共享。即使所有操作互斥执行，两个先后到达的合法事件仍可能属于不同请求。这里需要时间上的身份区分，不应把互斥和归属混为同一属性。

## 3  行为契约、接口自动机和协议验证

**接口自动机。** [de Alfaro 与 Henzinger，FSE 2001](https://web.cs.wpi.edu/~heineman/html/teaching_/CS562/p109-de_alfaro.pdf)区分输入、输出和内部动作。经典乐观兼容性允许存在能避开错误的环境。若应用环境固定，仍需把实际允许的中断、迟到通知等行为纳入模型。[Ptolemy II 的独立实现](https://github.com/icyphy/ptII/blob/99295d3e3c211408285b7dd13cb058ad4772baed/ptolemy/domains/modal/kernel/ia/InterfaceAutomaton.java#L269-L310)构造乘积并[剪除非法状态](https://github.com/icyphy/ptII/blob/99295d3e3c211408285b7dd13cb058ad4772baed/ptolemy/domains/modal/kernel/ia/InterfaceAutomaton.java#L1963-L2032)。这不是原作者论文实验仓库。适合检查“取消后还允许哪些动作”。必须给动作加上足够的实例、缓冲和请求抽象，才能区分两个同名完成事件。自动机并不排斥这种扩展。

**Singularity。** [ISSTA 2009 分析](https://sites.cs.ucsb.edu/~bultan/publications/issta09.pdf)用可实现性条件分析 90 多份通道契约，发现 2 份允许死锁，一份取自文档，一份取自系统。说明“各方遵守本地契约”和“组合全局保证”需要单独验证。不能说发现了两起生产事故。可借用其方法检查请求者与驱动是否各自在等对方释放资源。

**Dingo。** [EuroSys 2009，§2 表 1–2](https://ryzhyk.net/publications/Ryzhyk_CKH_09.pdf)分析 13 个 Linux 驱动的 498 个历史缺陷，表 2 中有 8 项资源所有权协议违反。作者用显式协议和事件驱动的串行处理应对协议与并发问题。[消息驱动验证的后续工作](https://ryzhyk.net/publications/Amani_CDLRZ_12b.pdf)把驱动架构和验证工具结合，进一步检查实现。该路线已经接近我们希望表达的协议约束，必须对比。不把桌面驱动样本比例外推到 MCU。未取得可核实的 Singularity / Dingo 原实验源码，这两项依据论文。

**Rumpsteak。** [PPoPP 2022 原论文](https://doi.org/10.1145/3503221.3508404)及[作者实验归档](https://zenodo.org/records/5786034)用多方会话类型处理异步消息及安全重排。[Rust 的 Receive](https://github.com/zakcutner/rumpsteak/blob/0ecfa0d31e98b707150b97c3e57b80b77b68c141/src/lib.rs#L161-L190)消费当前状态，返回消息与后继状态。这里更正上次讨论中的 PLDI 归属。取消、重复和超时若在协议内显式建模，类型方法可以处理其中多种情况。物理设备不会自动成为受该类型检查的协议参与者，需要可核验的适配层。

## 4  Rust 安全系统、类型身份与实现验证

| 工作 | 既有设计和验证 | 适用于本项目的边界 |
|---|---|---|
| [Theseus，OSDI 2020](https://www.usenix.org/conference/osdi20/presentation/boos) · [内存子系统](https://github.com/Theseus-OS/Theseus/blob/1fbfe567075a65ed749b6680db1aeb538819c70c/kernel/memory/src/lib.rs#L1-L31) | 减少跨组件保留的状态，让所有权和生命周期约束映射资源，支持更独立的组件演化 | 先尝试消除共享状态。已交给设备的操作不能仅靠删除软件对象证明终止 |
| [Asterinas，ATC 2025](https://www.usenix.org/conference/atc25/presentation/peng-yuke) · [本地 OSTD wait.rs 第 209–273 行](https://github.com/le-monde-bleu/asterinas/blob/9972c73a9a73ed1b845b8c73b29bce6510fa3948/ostd/src/sync/wait.rs#L209-L273) | 安全框架集中保护内存操作。等待取消路径关掉 waker 后复查条件，Waiter 析构时关闭 waker，此后旧唤醒可成为空操作 | 每次等待建立独立对象是请求序号之外的直接替代。关闭唤醒对象不会停用设备或消除已入队数据。引用本地提交作架构对照，路线 A 不依赖 OSTD |
| [GhostCell，ICFP 2021](https://plv.mpi-sws.org/rustbelt/ghostcell/) · [论文、Rust 与 Coq 入口](https://plv.mpi-sws.org/rustbelt/ghostcell/paper.pdf) | 将同一品牌的访问权限与数据分离，提供 RustBelt 语义证明及数据结构基准 | 适合约束同型不同实例。一个实例连续两次操作若共享品牌，还要引入新作用域或其他身份信息 |
| [SquirrelFS，OSDI 2024](https://www.usenix.org/conference/osdi24/presentation/leblanc) · [类型标志](https://github.com/utsaslab/squirrelfs/blob/e49c0125effc7e3ebd3b834d554ac4a498667b83/linux/fs/squirrelfs/typestate.rs#L1-L38) | Dirty、InFlight、Clean 等状态参与更新顺序约束。通过重新设计持久化协议使合法顺序可由类型检查，并对比 NOVA、WineFS | 可借用其“先重构协议再编码”的做法，不能直接继承崩溃一致性证明 |
| [Omniglot，OSDI 2025](https://www.usenix.org/system/files/osdi25-schuermann.pdf) · [IDMismatch](https://github.com/omniglot-rs/omniglot/blob/70989be54dfab218f9eb5ab3f67dd145f45b19c7/omniglot/src/lib.rs#L59-L68) | 对跨语言交互使用品牌、作用域与动态验证。公开错误类型明确描述类型正确但实例不匹配的情形。论文表 2 分离隔离与验证成本 | 异域身份检查已有直接先例，不能将实例号本身作为创新。外部调用边界与设备延迟完成还需分开建模 |
| [Converos，ATC 2025](https://www.usenix.org/system/files/atc25-tang.pdf) · [作者团队说明](https://github.com/Disalg-ICS-NJU/Conformance) | 用多层 PlusCal 模型和一致性检查研究 Asterinas 12 个并发模块，报告 20 个问题。图 3 展示唤醒后重新等待的对象已经失去未来唤醒者 | 直接说明进展性需单测。团队仓库说明 Converos 工具未公开，本轮未运行其验证器。不能将图 3 等同于本地当前版本的缺陷 |
| [Atmosphere，SOSP 2025](https://mars-research.github.io/doc/2025-sosp-atmo.pdf) · [实验说明](https://github.com/mars-research/sosp25-artifact/blob/993bbb9f2c3190bdeccfda0e13b61f03bed4d454/README.md) | 用 Rust 和 Verus 证明对高层规格的精化，约 6000 行可执行代码，论文报告证明代码与执行代码平均 3.32:1 | 证明规范和实现联系是已有路线，工程投入必须计入。不能把小范围有界枚举与完整精化证明等价比较 |

## 5  横向结论

1. “普通函数签名不足以独立表达全部协议”有直接证据。不能升级为“类型系统无法表达协议”。Rumpsteak、SquirrelFS 和 Omniglot 分别提供相反例子。
2. “集中所有权必然妨碍替换”被 TinyOS 和 Tock 的结构反例否定。集中的是队列、资源记录或终态决策，底层实现仍可替换。替换必须遵守同一语义前提。
3. “实现提供了 cancel 就能回收”与 Tock、Zephyr 的实际协议不符。可立即返回的逻辑取消、终态通知、缓冲区归还和通道恢复应分别建模。
4. “凡是不能同步排空就必须禁止组装”也过强。见[补充实验](ARCHITECTURE_STUDY.md)。如果旧请求仍独占通道且最终只出现一次终态通知，可以延迟复用。缺少进展承诺时，这种策略仍可能永久占用资源。
