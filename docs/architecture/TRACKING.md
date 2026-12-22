# 构件化架构重构追踪

## 2026-12-22 · P7 独立开发者验收

从 [P6 a53a478](https://github.com/le-monde-bleu/tinkertoy-rs/commit/a53a4780de91956c0d045cb0721c129e457f9736) 干净检出开始。[开发者指南](DEVELOPER.md) · [接入及复测文件清单](../../results/architecture-p7/inputs.json) · [完整重建命令](../../tools/p7_rebuild.py) · [测试摘录](../../results/architecture-p7/acceptance/checks.txt)

### 验收结论与修改范围

通过四槽共享栈事件系统的工程验收。本轮由同一开发者模拟下游接入，没有招募独立受试者，没有测量学习成本。P6 原样接入会遇到限制。旧 ARM 与 PC 共享入口只认识 Monitor 和 Actuator，命令行及 v86 桥接器也限定了角色名。本轮先修正这些限制，保留旧绑定及处理函数白名单。新事件系统从自己的工程目录提供禁止 unsafe 的绑定，未启用旧的处理函数替换服务。两平台启动代码仍是可信边界，接入工程和 build.rs 需要审查。

| 变更归属 | 接入范围与验证 |
|---|---|
| [应用](../../extensions/developer/temperature/src/lib.rs) | 新增温度探头样本校验与阈值判断，无内核依赖 |
| [构件](../../extensions/developer/urgent/src/lib.rs) | 新增 Urgent，实现 Scheduler<4>，仅依赖 tt-interfaces。位图保存等待者，保存一个父栈指针。非法和重复请求不改变顺序 |
| [系统](../../systems/thermal/main.rs) | 独立清单、锁文件、构建选项、类型组合、启动与[服务绑定](../../systems/thermal/bindings.rs)。复用现有事件注册表、控制器、派发器和板级端口 |
| 一次性框架改动 | systems/common 下四个文件、tools/system_build.py、ia32/bridge.mjs。原应用、通用构件库、接口、平台和板级源码均未改动 |

实测在仅含所需依赖的临时树中重新链接 Thermal，两平台均无需根 Cargo.toml、原应用、原绑定或原系统，锁文件共 12 个包。初次严格比较 ELF 失败，定位到符号字符串表。现检查 .strtab 没有分配标志且不与任何 PT_LOAD 文件区间相交，屏蔽它后其余字节必须完全一致。新绑定未使用旧的 ARM 服务参数，Clippy 拒绝后改为条件读取。

两平台分别注入 5 组请求，每组在有效样本前发送 3 个无效帧。0、79、30 只返回遥测，80、125 先告警后遥测。系统先投递遥测，告警后投递却优先执行。该现象验证了新构件实际参与调度。[ARM 原始记录](../../results/architecture-p7/client/thermal/record.json)与 [IA-32 原始记录](../../results/architecture-p7/client/ia32/record.json)同时保存了输入与输出。使用单请求应答协议，未验证多个有效样本连续覆盖同一数据槽的语义。

### 重建与回归

- 本机 Windows 从无项目构建产物的检出启动，沿用安装好的 [Rust 与 Cargo 1.82.0](../../results/architecture-p7/environment.json)、Python 包、xPack 工具、v86、BIOS、作者及 RTOS 源码。没有复用旧系统镜像或旧 Zephyr 构建目录。Git 本地克隆在沙箱内启动失败，改用获准的本地克隆。各测试组可分开运行，本次部分并行，重建脚本按依赖串行排列。Zephyr 的调试信息带有检出路径，归档前去掉调试信息，比对三个镜像全部装载段，再复跑端口测试。
- 工作区和下游共 213 次测试通过，含配置重复。Compact 6 次，新增应用和构件 2 次。格式、Clippy、15 包 28 项独立检查、未声明依赖反例、24 个组合、9 组编译反例、4 组构件反例、两种编码各 532480 例通过。原四系统独立重建 8 个镜像。两平台的 [Compact 14 项对照](../../results/architecture-p7/compact/delta.csv)通过。
- Cortex-M3 QEMU 与 IA-32 v86 覆盖默认应用、生命周期、动态和保留策略、串口边界、三板联动、Gateway 分片和连续帧。20 个默认镜像符号检查和 7 个 IA-32 默认镜像指令扫描通过。另验 Thermal、原版 C++ 与修正对照、FreeRTOS 和 Zephyr。[端口数据](../../results/architecture-p7/acceptance/ports/summary.json)含独立的 1000 次 Gateway 往返。表 VIII 等历史实验仅离线复核，未作为新测量。
- [P6 的 Cortex-M3 组合矩阵](../../results/architecture-p7/matrix/resources.csv)重新构建并执行，14 个合法组合通过，7 个冲突组合被预期拒绝，42 对 RAM 与服务跟踪通过，140 项散列复核。IA-32 跑对应平台套件，未将 ARM 服务跟踪外推至 IA-32。
- [Rust 词法审计](../../results/architecture-p7/audit/unsafe.csv)统计范围包含新增应用、构件及系统。源码 6210 → 6360 行，unsafe 关键字行、块内行、覆盖行仍为 59、56、90。逐文件未增加 unsafe，词法计数不能证明运行期安全。

### 资源开销

[原始 main 对照](../../results/architecture-p7/delta.csv)使用 ad77ef9 和原本的构建选项。[受控对照](../../results/architecture-p7/p1/delta.csv)使用 P1 a859222 的源码，IA-32 复用 P2 构建驱动，使 LTO 和禁用 SSE 的设置一致。两组基线各 20 个 ELF 与对应历史归档逐字节相同。ARM 使用相同内存区域、栈预留和负载，链接脚本沿用各阶段版本。下面列受控结果，单位 B。

| 系统 | ARM Flash P1 → P7 | 静态 RAM P1 → P7 | MSP 水位 P1 → P7 | 最大 PSP 水位 P1 → P7 | IA-32 文件段 P1 → P7 |
|---|---:|---:|---:|---:|---:|
| Monitor | 5697 → 5717 | 72 → 72 | 168 → 184 | 280 → 280 | 6510 → 3961 |
| Actuator | 4999 → 5239 | 72 → 72 | 104 → 104 | 184 → 184 | 3401 → 3649 |
| Gateway | 7376 → 7424 | 120 → 120 | 320 → 320 | 256 → 256 | 5775 → 5843 |
| Thermal | 4701 | 40 | 96 | 176 | 3181 |

Thermal 为新增系统，ARM 另预留 1040 B 栈池，IA-32 装载段共 34085 B。静态 RAM 排除栈池。水位来自运行后填充值，比对同负载的高水位，不代表最坏上界。IA-32 文件段为 PT_LOAD 的 p_filesz 之和。

受控比较 73 项中 34 项变化。六种 ARM Lifecycle 的 Flash 减少 538–1174 B，最大 PSP 均减少 8 B，堆记录相同。P5 引入的拒绝处理及布局检查伴随 Actuator 增加 232 B 和 Monitor 的 MSP 增加 16 B。IA-32 Monitor 的缩小主要出现在 P5，当时格式化相关符号消失。未做逐函数因果归因。若直接使用 main，IA-32 Actuator 文件段看似减少 6481 B，统一编译选项后反而增加 248 B。不可将编译选项的收益归于构件化。

[P6 → P7](../../results/architecture-p7/p6/delta.csv) 的 73 项开销均不变。[二进制复核](../../results/architecture-p7/identity.csv)另列逐镜像差异，资源相同不保证指令与只读数据完全相同。Gateway 的 ARM 模拟器 1000 次往返中位数为 main 5.788 ms、受控 P1 5.539 ms、P7 5.238 ms。宿主并行负载和模拟器调度未受控，不据此声称提速，无实板时延数据。

## 2026-12-22 · P6 构件组合实验

基线为 [P5 提交 73b1234](https://github.com/le-monde-bleu/tinkertoy-rs/commit/73b12348b80e199af90c89808b87fd7fec8ddf80)。[实验方法与复测](EXPERIMENTS.md) · [实际配置](../../systems/matrix/profiles.toml) · [结果总表](../../results/architecture-p6/matrix/resources.csv) · [逐项差值](../../results/architecture-p6/matrix/delta.csv) · [服务路径](../../results/architecture-p6/matrix/services.csv) · [测试摘录](../../results/architecture-p6/acceptance/checks.txt)

### 设计与实现

- 追加独立 [matrix 工程](../../systems/matrix/Cargo.toml)，保留四个生产系统的原入口。以同一份 Monitor 业务函数、同一组读数、相同板卡与编译选项，比较共享栈协作事件、共享栈抢占事件和独立栈短生命周期线程。每次采样后等到相关工作完成。只要求外部字节流相同，内部允许抢占、排队和让出次序不同。
- [14 个合法组合](../../results/architecture-p6/matrix/builds.csv)全部链接并通过 Clippy。三次普通启动和三次带插件启动均完成，合计 84 次。每次 32 个读数和 16 条告警均符合预期。另有 7 组冲突配置按预期被拒绝，未计入合法构建成功率。跟踪 69 个输入文件，按现有配置选择时源码和配置文件改动数均为零。选项通过命令行传入，新增一组预置需要编辑 profiles.toml。
- 复用 P5 事件控制器并保留完成后的兄弟帧安装顺序。独立线程使用 Controller 管理三块等长栈。修正初版线程入口对栈字段的访问，初始 SP 从控制器实际分配的栈块取得。实验中发现两类分配成本应分开，补做 Fixed 与 FreeList 的运行期对照，独立于启动时的 Heap 与 Bitmap。
- 将原有 QEMU 栈跟踪插件增加为可选的服务跟踪模式，保留原模式。每个服务的进入、返回和上下文切换均与独立固件计数核对。普通启动的水位与带跟踪启动的服务统计分开取得。三次重复统计均一致。[离线核验](../../tools/p6_report.py)由原始 ELF、SRAM、UART 和异常边界文件重建统计，复核 140 项哈希。
- 冲突测试最初将 rustc 的终止摘要当成了另一条编译错误。已单独过滤终止摘要，仍要求实际错误与配置表精确匹配。修正拒绝记录写入时换行参数的转义错误后重新跑完全部配置。[拒绝记录](../../results/architecture-p6/matrix/reject.json)区分模型、队列、任务属性和时间片冲突，linked 加 untimed 是当前构造接口限制。

### 执行模型对照

空间单位为 B。栈区含每块 16 B 头部。所有镜像另有 2048 B 的 MSP 预算。PSP 列逐栈列出峰值。最后一列为 32 次采样期间全部 SVC 处理路径的客体指令数，不计启动与最终 DONE 写出。

| 组合 | Flash | 静态 RAM | 栈区 | MSP | PSP | SVC 次数 | 切换次数 | SVC 指令 |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| 协作事件 | 4837 | 128 | 1040 | 104 | 280 | 369 | 80 | 39785 |
| 抢占事件 | 4881 | 128 | 1040 | 104 | 400 | 369 | 96 | 40281 |
| 线程，时间片 2 | 8483 | 208 | 3120 | 392 | 112 / 120 / 168 | 449 | 176 | 99490 |

抢占事件多出 16 次立即切换，与 16 条通知一一对应。投递路径增加 1936 条指令，完成路径减少 1440 条，净增 496 条。读数回调被通知嵌套时，PSP 水位多 120 B。线程比协作事件增加 2080 B 预留栈、80 B 静态 RAM 和 3646 B Flash，等待服务从 32 次变为 112 次。该结果同时包含线程创建、回收和批次同步成本，不能解释为单次线程切换的开销。

### 单项替换及取舍

- **就绪队列**。在相同单级、三任务容量下，将线程 FIFO 换成 Linked，Flash 增加 36 B，静态 RAM 和切换次数不变，服务指令增加 1232 条。不能据此推断大队列下的表现。
- **时间片**。1、2、4 个逻辑 tick 分别发生 336、176、96 次切换，服务指令为 123010、99490、87730。每个工作函数只有 3 次 tick，因此时间片 4 和无预算组合在本负载下都没有由 tick 触发的切换。去掉预算相对时间片 4 再减少 104 B Flash、8 B 静态 RAM 和 3344 条服务指令。
- **任务属性**。相对无附加属性，Packed 和 Attributes 均增加 8 B 静态 RAM 和 24 B MSP 水位。两者 Flash 分别增加 131、64 B。Packed 多执行 2368 条服务指令。当前任务表大小和对齐下未观测到打包属性在整机静态 RAM 上的收益。
- **启动栈**。Bitmap 相对 Heap 在协作事件和线程镜像分别减少 472、468 B Flash，启动 SVC 分别从 425、1804 条指令降至 183、986 条。业务期服务指令和栈区预算不变。Bitmap 要求固定块布局。
- **运行期栈块**。FreeList 相对 Fixed 多占 880 B Flash、24 B 静态 RAM 和 68 B MSP 水位，服务指令增加 2160 条。其中创建多 1040 条、回收多 1120 条。等长栈没有利用可变长度分配能力。
- **动态堆**。按需释放与保留空队列的峰值均为 176 B。释放模式申请和释放各 99 次，结束时占用为零。保留模式仅申请 3 次，结束时仍持有 176 B，服务指令从 172591 降至 141159。两种镜像均预留 1024 B 动态堆，已计入 1484 B 静态 RAM。该对照体现空队列复用的时间与存储取舍，不应把存活字节直接视为泄漏。

### 回归和复建

[默认配置对照](../../results/architecture-p6/delta.csv)的 20 个镜像、73 项资源指标与 P5 全部相同。P5 的 [compact 组合](../../results/architecture-p6/compact/delta.csv)重新构建、运行并复核 14 项配对指标。根工作区 211 次测试通过，含重复用例，另有两个外部实例和六项下游测试。15 个包依赖、28 次独立检查、8 次隔离构建、7 个未声明依赖反例和 13 组原有编译反例通过。原 C++ 24 组调度配置、24 项行为探针、两种 FIFO、生命周期和两条各 532480 个输入的协议测试通过。

ARM 严格串口、三板联动、打印、栈基址、六种生命周期及堆记录通过。沿用 P5 的 C++ 修正版与 eval 对照。IA-32 七个镜像通过指令检查及 v86 回归。FreeRTOS 和 Zephyr 重建，连同 IA-32 验证九个移植镜像、边界输入、三板联动和各 1000 次请求。历史归档回放单列，不计入新实验。[unsafe 同口径检查](../../results/architecture-p6/audit/unsafe.csv)纳入新系统工程，源码从 5874 增至 6210 行，关键字、块覆盖和全部覆盖仍为 59、56、90 行。主机端 QEMU 插件不计入固件统计。

复建时沿用 P4 默认命令，将生命周期参数替换为 --p6。P5 下游测试和 p5_negative.py 仍运行。归档用 p6.py 与 p6_variants.py 代替前一阶段的同名脚本，顺序为默认 capture、变体 build、变体 capture、两组 check。新组合使用[实验复测命令](EXPERIMENTS.md)。只复核数据可运行下列命令。

~~~powershell
python tools/p6.py check
python tools/p6_variants.py check
python tools/p6_report.py check
~~~

新组合固定在 LM3S811 模拟板，IA-32 等只承担已有系统的回归。服务指令是 QEMU 客体执行计数，不能换算为实板时延。测量镜像含 68 B 计数器及实验驱动，不能与生产镜像直接做框架净开销比较。

## 2026-12-22 · P5 模块替换

基线为已推送的 [P4 提交 627ce25](https://github.com/le-monde-bleu/tinkertoy-rs/commit/627ce259c1adf965e46047d9c3cea8cab6c7e174)。[接口与接入指南](MODULES.md) · [测试摘录](../../results/architecture-p5/acceptance/checks.txt) · [P4 与 P5 默认配置](../../results/architecture-p5/delta.csv) · [P5 两套实现](../../results/architecture-p5/compact/delta.csv)

### 过程、所有权与行为

1. P4 的事件系统直接持有具体调度器和 Registry，ARM 启动代码直接调用 Heap。P5 用 const 泛型把调度器、注册表和控制器的槽数关联起来，两个端口选择同一组类型。下游 [tt-compact](../../extensions/compact/src/lib.rs) 通过正常 Cargo 依赖接入。仅在开发依赖中引用默认事件引擎进行对照。
2. 默认系统组合 Managed、Registry、Sensor 或 Valve、Direct、Heap。第二套组合 Counted、Slots、Scan、Eager、Bitmap。默认调度在入队时维护次序，Scan 在完成事件时扫描等待槽。默认控制器查询调度器，Counted 缓存忙位。Direct 在调度后解析回调，Eager 先取候选入口，排队事件在执行前重新解析。容量统一为包含 idle 的 4 个注册槽、4 个等待位置、最多 4 层活动帧。
3. 修正拒绝语义。原 ARM 的投递服务可先回复成功再发现等待队列已满，IA-32 同一路径对拒绝结果调用 unwrap。现在两端的服务 1 对拒绝返回 u32::MAX，不创建帧。中断投递失败保留原栈指针。正常负载行为沿用 P4。两端服务号、白名单和异常入口保持原有平台差异。
4. ARM 启动栈使用 StackPool。默认四个系统都经过栈布局检查，替换实现实际用于 Monitor 和 Actuator。Bitmap 保留原头部布局，验证偏移后再交给平台。IA-32 原本静态预留栈，本阶段在该端口替换四个事件模块。下游队列与任务属性另在主机线程控制器测试中验证。Gateway 的 Workers、Lifecycle 的动态线程控制器和动态堆没有整套替换。
5. [unsafe 审计](../../results/architecture-p5/audit/unsafe.csv)从 P4 的 5481 行扩至 5874 行，含下游库源码。unsafe 关键字行、块覆盖行和总覆盖行保持 59、56、90。事件模块能影响回调和恢复计划，仍需信任其遵守行为契约。容量匹配和 Safe Rust 不保证实现自身的调度正确性。

### 回归与问题定位

- 根工作区四组测试累计 211 次通过，含重复用例。另有两个外部实例、15 包依赖核对、28 次独立检查、7 个未声明依赖反例，以及无根包和无其他应用的 8 次独立构建。默认和 compact 镜像均通过 Clippy，两个工作区和系统入口通过格式检查。
- [下游测试](../../extensions/compact/tests/conformance.rs)六项通过。两种整套组合对照和四种单模块对照各执行 128 轮，每轮 256 步，共 196608 步。每一步对照返回值、注册项和忙状态。覆盖满队列、重复事件、忙注销、回调替换、初始化回滚、跨池释放及复用。另以相同输入单换排序策略，确认协作调度下下一事件分别是 2 和 3。线程测试固定调度器，逐项替换就绪队列和任务属性，检查运行、就绪、阻塞及回收状态。
- [四个下游编译反例](../../tools/p5_negative.py)各有可编译正例，缺调度器、缺派发器、注册容量不匹配触发 E0277，重复释放同一凭据触发 E0382。原 9 组编译反例及其对照也通过。修正审计脚本迁移时遗留的语法错误后完整重跑组合、FIFO、编译反例及协议检查。
- 原 C++ 24 组调度对照、[24 项行为探针](../../results/architecture-p5/audit/cases.csv)、2/4 任务 FIFO、生命周期对照均通过。两条协议路径各 532480 项，接受 41333、拒绝 491147。复用已构建的 C++ UART 与 idle 修正版及 eval 对照。默认镜像严格负载每侧 3 次读数、32 个阀门周期和 1000 次网关请求。ARM 六种生命周期、堆记录、打印和向量探针通过。IA-32 七个镜像经指令检查并在 v86 运行，动态和保留策略各三次。
- FreeRTOS 和 Zephyr 重建并逐字节核对 P3 存档，连同 IA-32 通过边界、三板联动及各 1000 次请求。compact 在 ARM 复用相同的 3 次读数、32 周期及严格灌溉联动。PC 复用同一串口用例，仅替换两个事件镜像。历史活动栈归档仅回放，本轮用模拟器 SRAM 水位，不推断实板时延。

### 资源与优化

按 P4 相同的目标、编译档位、栈预算和应用输入，直接回放已提交的 P4 镜像。20 个默认镜像 73 项指标中 55 项不变、16 项增大、2 项减小。下表单位均为字节。ARM 的静态 RAM、预留栈区和 PSP 最大值在 P4、P5 默认和对应下游实现间一致。

| ARM | Flash P4 → P5 默认 → compact | 静态 RAM | 栈区 | MSP P4 → 默认 → compact | 最大 PSP |
|---|---:|---:|---:|---:|---:|
| Monitor | 5663 → 5717 → 5353 | 72 | 1040 | 168 → 184 → 144 | 280 |
| Actuator | 5007 → 5239 → 4541 | 72 | 1040 | 104 → 104 → 80 | 184 |
| Gateway | 7412 → 7424 | 120 | 4160 | 320 → 320 | 256 |
| Gateway fmt | 10584 → 10596 | 120 | 4160 | 320 → 320 | 432 |

ARM 的 stack-exp 三镜像 Flash 分别增加 28、210、12 B，六种 Lifecycle 增加 16–20 B，堆记录与 P4 一致。默认 Actuator 的 Flash 增加 232 B，Monitor 的 MSP 增加 16 B。默认构建保留原调度策略供比较。此次还改变了投递拒绝处理和栈布局校验，不能把所有增量都归因于 trait。

| IA-32 | PT_LOAD 文件字节 P4 → 默认 → compact | PT_LOAD 装载字节 P4 → 默认 → compact |
|---|---:|---:|
| Monitor | 6630 → 3961 → 3873 | 37554 → 34885 → 34805 |
| Actuator | 3537 → 3649 → 3689 | 34469 → 34581 → 34613 |

其余五个 IA-32 默认镜像的两项指标均不变。Monitor 默认版的 .text 减少 2272 B，.rodata 减少 397 B。P4 符号表中可见 Id 的 Debug 和格式化函数，本轮拒绝路径显式处理错误后这些符号消失。未对该默认版变化逐函数消融。

[下游 IA-32 Monitor 消融](../../results/architecture-p5/diagnosis/stages.csv)保留了三版数据。第一版使用 copy_within 移动等待区，文件段 8264 B，检测到 5 个 core 格式化函数。仅改为四槽有界移动降至 3889 B，相关符号归零。随后将活动编号和父栈指针分开存放，降至 3873 B。两步合计使 ARM 两个事件镜像的静态 RAM 从初版 88 B 回到 72 B。中间版只做构建和分段诊断。首版和最终版均跑过应用回归。复建诊断版本时，在两份独立的 P5 副本各自用 git apply --unidiff-zero 应用该目录的 initial.patch 或 shift.patch，再构建 monitor --arch ia32 --compact。

### 复测方法

沿用 P4 下节的默认回归命令，生命周期的写入和离线复核均改用 --p5，跳过末尾的 P4 capture 及路径消融。此次把 parity 拆成相同的 demo-corrected、probes、console 和 ia32 子命令。完成默认测试后执行以下步骤。最后三行可离线复核已保存结果。capture 会写入当前 P5 存档。

~~~powershell
cargo fmt --manifest-path extensions/compact/Cargo.toml --check
cargo test --manifest-path extensions/compact/Cargo.toml --offline --locked
cargo clippy --manifest-path extensions/compact/Cargo.toml --all-targets --offline --locked -- -D warnings
python tools/p5_negative.py
python tools/p5.py capture
python tools/p5_variants.py build
python tools/p5_variants.py capture
python tools/p5.py check
python tools/p5_variants.py check
python tools/p5_diagnosis.py check
~~~

## 2026-12-22 · P4 独立系统组装工程

基线为 [P3 提交 6d9075e](https://github.com/le-monde-bleu/tinkertoy-rs/commit/6d9075ecea77bd0b63fa785204cecf5ff82a8205)。[组装指南](SYSTEMS.md) · [测试摘录](../../results/architecture-p4/acceptance/checks.txt) · [资源对照](../../results/architecture-p4/delta.csv) · [链接检查](../../results/architecture-p4/symbols.csv)

### 实现与取舍

- 参照 Kernel-Moisture 的 EventScheduler.hpp、EventDispatcher.hpp 和 Main.cpp，把调度与任务表示、服务映射、启动连接放到系统工程。Monitor、Actuator、Gateway、Lifecycle 各用一份独立 Cargo 清单和锁文件。各自按需直接引用内核构件及单个应用。保留共享派发器以复用参数校验、栈帧边界和异常返回协议。系统选择映射类型，构建脚本把包名转换为编译条件，板卡代码无需识别应用。
- 原事件绑定同时引用 Monitor 和 Actuator。拆分后只有 Monitor 引用读数替换入口，只有 Actuator 包含阀门控制。Gateway 独立管理阻塞接收，Lifecycle 选择静态或动态调度。两平台八个默认镜像完成链接后移除旧裸机入口，保留根库兼容导出、主机控制器和内核探针。移植层直接使用任务与内存库。
- [隔离构建](../../tools/p4_isolated.py)每轮仅复制选定系统、单个应用与绑定、所需构件和公共目录，不复制根包或其他应用。四套工程在 ARM 和 IA-32 均从空目标目录构建成功。含自身的包数依次是 12、12、11、10。Gateway 不引入事件库，Lifecycle 也不引入执行库。
- [镜像检查](../../tools/p4.py)验证 20 个 ELF 的入口、对应业务回调、kmalloc/kfree 和 ARM 打印服务。两种动态配置保留分配入口，静态镜像不含这些符号，stack-exp 不含 ARM 打印服务。检查依赖当前编译器的符号命名，内联代码需结合依赖图与功能测试判断。新角色仍需登记，完整模块替换接口留给 P5。
- [unsafe 对照](../../results/architecture-p4/audit/unsafe.csv)将两侧的四个 ARM 入口和 print-probe 的 C 调用纳入统计。P3 与 P4 同口径分别为 5431、5481 行，unsafe 关键字、块覆盖、全部覆盖均为 59、56、90 行。原 board 拆出的 Gateway 模块和公共入口合并核对上限。与前一节 P3 的范围不同。依赖约束不提供运行时地址空间隔离。

### 问题与复测

1. 切换 Cargo 工程后链接器按包目录查找脚本，首次链接失败。驱动改为显式解析脚本与 C 探针对象的绝对路径。1 KiB MSP 断言重链接仍与默认三个 ARM 镜像逐字节相同。
2. 并行验证时出现 QEMU 申请 1 GiB JIT 缓存失败、控制器连接被拒。将板级和联动测试的 TCG 缓存限制为每进程 32 MiB，控制器仅在本机端口拒绝连接时限时重试，不重发业务请求。六种生命周期配置及离线复核、Rust 三板联动和三个移植对照均重新通过。模拟器缓存不计入目标机内存。
3. 第一版 IA-32 的 .rodata 增加 20–60 B。检查发现源位置字符串含多层父目录。仅改变路径映射重建六个镜像，.rodata 减少 28–60 B，.text、.data、.bss 长度不变。采用归一化路径，保留[未归一化镜像与分段对照](../../results/architecture-p4/path-control/sections.csv)。文件段差值包含路径与布局影响，不能全部归因于组装机制。

### 资源对照

相同工具链，沿用 P3 的 release 优化、栈预算及负载。P4 将 IA-32 应用入口由直接 rustc 切换到 Cargo 驱动。基线从已提交的 ELF、RAM 和哈希回放。20 个镜像共 73 项指标，61 项相同，11 项减少，1 项增加。单位为字节。

| Cortex-M3 | Flash P3 → P4 | 静态 RAM | 预留任务栈区 | MSP 水位 | 最大 PSP 水位 |
|---|---:|---:|---:|---:|---:|
| Monitor | 5667 → 5663 | 72 | 1040 | 168 | 280 |
| Actuator | 5035 → 5007 | 72 | 1040 | 104 | 184 |
| Gateway | 7412 → 7412 | 120 | 4160 | 320 | 256 |
| Gateway fmt | 10584 → 10584 | 120 | 4160 | 320 | 432 |

ARM 已测 RAM、栈预算及水位均未变。stack-exp 的 Monitor、Actuator 分别减少 4、20 B Flash，Gateway 不变。六种[生命周期配置](../../results/architecture-p4/after/lifecycle/arm.json)各项不变，动态堆峰值 208 B，释放和保留策略的快照与 P3 一致。

| IA-32 | PT_LOAD 文件字节 P3 → P4 | PT_LOAD 装载字节 P3 → P4 |
|---|---:|---:|
| Monitor | 6658 → 6630 | 37590 → 37554 |
| Actuator | 3549 → 3537 | 34481 → 34469 |
| Gateway | 5847 → 5843 | 49107 → 49111 |
| Lifecycle | 12929 → 12921 | 56333 → 56317 |
| dynamic | 27357 → 27357 | 71702 → 71702 |
| retained | 27501 → 27501 | 71846 → 71846 |
| kernel 探针 | 7513 → 7513 | 34341 → 34341 |

[分段结果](../../results/architecture-p4/ia32-sections.csv)中只有 Monitor 的 .text 减少 16 B，其余 .text 均不变。Gateway 的 .rodata 缩小 4 B，.data 起点提前 8 B，.bss 起点不变。可写段内部填充从 4 增至 12 B，装载段求和净增 4 B，实际可写对象大小不变。

### 回归与复现

工作区 fmt、Clippy、四轮 Cargo 测试累计 211 次通过，另有两个外部实例。15 包依赖核对、28 次独立检查、7 个未声明依赖反例、8 个独立系统镜像的格式与 Clippy 检查通过。原版 C++ 24 组调度组合、[24 项行为探针](../../results/architecture-p4/audit/cases.csv)、2/4 任务 FIFO、生命周期和 9 组编译反例通过。两种协议实现各验证 532480 项，接受 41333、拒绝 491147。

沿用已构建的 C++ 修正版及 eval 镜像。[严格串口对照](../../results/architecture-p4/acceptance/accept-apps/workload.json)每侧验证 Monitor 3 次、Actuator 32 周期和 Gateway 1000 次。ARM 的 Print.c、RAM 向量、回收和栈基址探针通过。IA-32 七个镜像通过指令扫描和 v86 功能回归，动态与保留各三次。FreeRTOS、Zephyr 重建后与 IA-32 一起逐项验证[九个移植镜像](../../results/architecture-p4/acceptance/ports/summary.json)，每套通过边界、三板联动和 1000 次 Gateway 请求。重建的六个 RTOS 对照与 P3 逐字节相同，直接引用 P3 存档，避免重复保存带本地调试路径的 Zephyr ELF。历史验收、逐指令活动栈和移植记录只回放。本轮未做实板测试，模拟器 RTT 仅留档。

在 P3 同一工具环境和对照缓存下按以下顺序执行。首次准备环境见 P2 的对照构建说明。仅复核归档时运行最后两行。写入模式更新 P4 目录。

~~~powershell
cargo fmt --all --check
rustfmt --edition 2021 --check systems/common/build.rs systems/monitor/main.rs systems/actuator/main.rs systems/gateway/main.rs systems/lifecycle/main.rs
cargo clippy --workspace --all-targets --all-features --offline --locked -- -D warnings
cargo test --workspace --offline --locked
cargo test --workspace --offline --locked --features alloc
cargo test --workspace --offline --locked --all-features
cargo test --offline --locked --features fmt-http
python tools/p1_workspace.py
python tools/p3_client.py
python tools/p4_isolated.py
python tools/system_build.py --lint
python tools/build.py
python tools/build.py --fmt
python tools/build.py --stack-exp
python tools/build.py --probes
python tools/round12/arm.py --p4 --write
python tools/round12/arm.py --p4 --offline
python tools/reproduce.py --offline --corrected --built
python tools/acceptance/applications.py
python tools/parity.py --corrected --built
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/assembly/run.py
python tools/round12/compare.py
python tools/acceptance/run.py
python tools/checks/negative.py
python tools/checks/wire.py
python tools/unsafe_audit.py --write
python tools/audit/run.py --write --host
python tools/unsafe_audit.py
python tools/audit/run.py --host
python tools/rtos_build.py
python tools/ports.py
python tools/acceptance/verify.py
python tools/verify_ports.py
python tools/verify_archive.py
python tools/verify_archive.py 2026-12-18-ia32
python tools/ia32_metrics.py
python tools/p4.py capture
python tools/p4_paths.py capture
python tools/p4.py check
python tools/p4_paths.py check
~~~

本轮分开运行 parity 中的 demo-corrected、probes、console 和 ia32，最终 IA-32 使用归一化路径。历史章节里的旧路径及命令对应各自提交。

## 2026-12-22 · P3 应用程序与应用接口独立化

基线为已推送的 [P2 提交 4472a4d](https://github.com/le-monde-bleu/tinkertoy-rs/commit/4472a4dc5c0f346b370779cc369096288bbf60bc)。[应用指南](APPLICATIONS.md) · [测试摘录](../../results/architecture-p3/acceptance/checks.txt) · [最终资源表](../../results/architecture-p3/delta.csv)

### 重构过程与边界

1. 对照两个平台的事件、线程和生命周期路径，提取读数、干湿告警、处理函数切换、阀门开闭、缺水、协议转换和生命周期工作函数。四个应用各自成为独立 no_std crate。两端通过相同的[事件](../../bindings/monitor.rs)、[网关](../../bindings/gateway.rs)和[生命周期](../../bindings/lifecycle.rs)绑定进入回调。
2. [tt-api](../../api/src/lib.rs) 按能力定义 Output、Sensor、Valve、Packets、Tasks 和 Batch，采用泛型静态分发。四个应用只引用该接口，前三个还依赖纯 Rust [协议库](../../protocol/src/wire.rs)。原 tt-services 和根包重导出 wire，保留控制器和 RTOS 对照的旧路径。
3. 初版从根库重导出应用，导致只使用内核的下游也编译四个应用。最终根包用开发依赖支持示例和测试。IA-32 驱动显式请求 Cargo 产物。新角色的任务表、服务路由和镜像装配仍由入口负责，P4 继续拆分。
4. 动态批次仅在 IA-32 原有路径运行。工作函数、申请数量、守卫检查和批次循环在应用包，PIT、堆和策略检查在适配器。ARM 单级调度让出、栈大小与任务返回方式由绑定处理。应用没有操作寄存器或传递裸入口地址的接口。

### 安全与回归

- 应用、接口、协议和绑定均禁止 unsafe。入口白名单、缓冲区借用、栈帧范围和中断屏蔽仍由系统入口及移植层维护。沿用 P2 文件上限，[unsafe 统计](../../results/architecture-p3/audit/unsafe.csv)保持 58 行关键字、55 行块覆盖、89 行全部覆盖。统计范围增加多个包，不能把总行数变化直接当作内核增量。
- 15 个包依赖方向正确，14 个库在两目标共 28 次独立检查通过。只复制 api、protocol 和四个应用，在无内核、平台源码的临时目录运行主机实例并完成双目标构建。直接引用根库和六个构件库的七个反例均触发 E0432。这只验证既定依赖图，不提供运行时保护域。
- fmt、Clippy、默认、alloc、全特性和根包 fmt-http 测试通过。四轮累计通过 211 次，含重复测试，另有独立下游实例。[五个主机用例](../../tests/applications.rs)覆盖 29/30、50/51、发送失败时不替换读数回调、缺水补水、重复关闭、二进制载荷、过期缓冲和生命周期失败。
- 原版调度组合 24 组、行为探针 24 项、2/4 任务 FIFO、9 组编译反例及其对照通过。两条协议路径各检查 532480 个输入，均接受 41333 个、拒绝 491147 个。严格负载每侧 3 次 Monitor 输入、32 次 Actuator 周期、1000 次 Gateway 请求。采用已有 UART 和空闲任务修正版作严格 C++ 对照，未修正演示的历史失败仍见 P2。
- ARM 六种生命周期配置和堆快照通过。IA-32 七个镜像通过指令检查及 v86 测试。FreeRTOS 和 Zephyr 重新构建，连同 IA-32 通过边界、三板联动和各 1000 次请求。[九个移植镜像](../../results/architecture-p3/acceptance/ports/summary.json)和[三个 ARM 应用](../../results/architecture-p3/acceptance/accept-apps/apps.json)哈希均已核对。旧活动栈和移植归档仅回放校验。

### 问题与资源取舍

初版通用生命周期回调直接 unwrap 和 assert，IA-32 三种生命周期镜像比 P2 增加 724–800 B，其中只读段增加 368–484 B。改为返回类型化错误，由绑定使用已有失败路径处理，同时检查创建、编号、唤醒、守卫及输出错误。Gateway 两种 ARM 配置的用户栈水位曾增加 8 B，内联循环后恢复。生命周期守卫通过引用传入 black_box，避免临时副本。保留[初版资源表](../../results/architecture-p3/first-delta.csv)及[初版分段](../../results/architecture-p3/first-ia32-sections.csv)，最终版保存镜像。多项调整一起复测，未单独分摊每一项的贡献。

相同编译参数和负载下对比 20 个镜像、73 项指标，26 项变化，单位 B。ARM 所有配置静态 RAM、预留栈与已测 MSP 不变。PSP 是填充值水位，stack-exp 只比较静态布局。

| Cortex-M3 | Flash P2→P3 | 静态 RAM | MSP | 最大 PSP P2→P3 |
|---|---:|---:|---:|---:|
| Monitor | 5731→5667 | 72 | 168 | 280→280 |
| Actuator | 5035→5035 | 72 | 104 | 184→184 |
| Gateway | 7412→7412 | 120 | 320 | 256→256 |
| Gateway fmt-http | 10584→10584 | 120 | 320 | 432→432 |
| Lifecycle full | 12905→11663 | 256 | 880 | 136→128 |
| Lifecycle trim | 12889→11643 | 248 | 856 | 136→128 |
| Lifecycle FIFO | 13101→11859 | 184 | 612 | 136→128 |
| Lifecycle flat | 13041→11799 | 168 | 580 | 136→128 |
| Lifecycle dynamic | 23402→22788 | 1452 | 852 | 136→128 |
| Lifecycle retained | 23406→22796 | 1452 | 836 | 136→128 |

IA-32 沿用 P2 禁用 SSE、整程序 LTO 的参数。汇总 PT_LOAD 文件段和装载后占用，[分段数据](../../results/architecture-p3/ia32-sections.csv)显示 Gateway 只读段增加 4 B，装载后受布局对齐影响减少 4 B。

| IA-32 | 文件段 P2→P3 | 差值 | 装载后 P2→P3 | 差值 |
|---|---:|---:|---:|---:|
| kernel | 7513→7513 | 0 | 34341→34341 | 0 |
| Monitor | 6674→6658 | −16 | 37606→37590 | −16 |
| Actuator | 3533→3549 | +16 | 34465→34481 | +16 |
| Gateway | 5843→5847 | +4 | 49111→49107 | −4 |
| Lifecycle | 13025→12929 | −96 | 56429→56333 | −96 |
| Dynamic | 27377→27357 | −20 | 71730→71702 | −28 |
| Retained | 27537→27501 | −36 | 71890→71846 | −44 |

仅在主机、QEMU 和 v86 上测试。模拟器往返时间受并发任务影响，仅记录样本。未测实板功耗、硬件时延或新的逐指令活动栈。

### 复核与重建

仓库根目录运行 python tools/p3.py check 可从归档重算表格并核对哈希。重建依赖 P2 环境。依次执行下方 P2 复建清单的 fmt、Clippy、四组 Cargo 测试、p1_workspace、reproduce、cpp、acceptance/applications、parity、assembly、round12/compare、acceptance/run、negative、wire、两项审计、rtos_build 和 ports。跳过 P2 的 baseline 与 capture，随后执行以下命令。写入模式只更新 P3 归档。

~~~powershell
rustfmt --edition 2021 --check ia32/apps.rs
cargo clippy --target thumbv7m-none-eabi --example lifecycle --example sensor --example actuator --example gateway -- -D warnings
python tools/p3_client.py
python tools/round12/arm.py --p3 --write
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/p3.py capture
python tools/p3.py check
~~~

本次复用 P2 中未修改的 C++ 镜像，分步构建后使用 --built 执行对照。优化后重跑受影响的 Rust 构建、主机四组、生命周期、串口、Print.c、栈布局、联动、IA-32 和移植实验。checks.txt 是本次命令日志摘录。

## 2026-12-22 · P2 硬件移植层

从已推送的 [P1 提交 a859222](https://github.com/le-monde-bleu/tinkertoy-rs/commit/a8592225f04f4407f09c362520fbcd2f5a72cc42) 出发。沿用单核、静态装配和 no_std。目标是让处理器机制、板级设备和应用选择分别有明确归属。此阶段仍通过私有 Rust 模块在最终镜像中静态绑定，各系统选择入口保留到 P4。

### 代码与调用关系

| 边界 | 改动 | 继续保留的约束 |
|---|---|---|
| [Cortex-M3](../../platforms/cortex_m3/mod.rs) | reset、异常进出、PSP/MSP、SVC 参数解码、PRIMASK 保存恢复和 WFI | reset 用 MSP，任务异常用 PSP，固定整数栈帧，无浮点扩展。RAM 起止由链接符号提供 |
| [LM3S811](../../boards/lm3s811/mod.rs) | PL011 双串口、接收屏蔽、时钟、向量表和[链接布局](../../boards/lm3s811/link.ld) | 启动先配置再通知主机。向量表写入时使用屏障，运行期只允许串行更新 |
| [IA-32](../../platforms/ia32/mod.rs) | Multiboot、GDT、TSS、IDT、通用寄存器切换、[中断及系统调用帧](../../platforms/ia32/context.rs)、IF 保存恢复 | 正常应用同特权级，独立探针保留 Ring 3 路径。故障向量不得解释为正常帧。探针载荷独立到 ia32/probe.s |
| [PC](../../boards/pc/mod.rs) | COM1 数据、COM2 就绪通知、8259、PIT、IRQ 应答和[链接布局](../../boards/pc/link.ld) | 先构造 IDT，再配置板卡，最后由启动汇编加载 IDTR。旧链接文件只转发 |
| [共享接口](../../platforms/io.rs) | Serial 提供读、写和接收中断开关。[主机实现](../../platforms/host.rs)模拟输入排队与屏蔽 | 屏蔽接收中断不清空缓冲。模拟器只验证接口语义，实际寄存器接线由 QEMU、v86 验证 |
| [中断分类](../../platforms/irq.rs) | 编译期约束服务、时钟、接收向量互异，其他向量进入故障或未知分支 | 当前部署分别绑定 11/15/22 和 255/32/36。旧 identify 保留给兼容调用，当前两种应用入口使用板卡提供的绑定 |

以 Gateway 为例，启动文件选择任务数和 Workers。板卡负责收字节，CPU 入口检查保存的栈帧，组装代码根据请求唤醒等待者，Workers 决定下一线程，最后由汇编恢复寄存器。通用构件没有新增设备依赖。当前 [ARM 组装入口](../../systems/common/arm/mod.rs) 和 [IA-32 组装入口](../../systems/common/pc/mod.rs) 仍管理状态、缓冲区借用和服务路由，业务回调仍待 P3 提取。该分层没有引入地址空间隔离。

### 发现的问题与安全前提

1. ARM 原先的异常入口只验证整个栈区，IA-32 写回也只检查总范围。改用[单栈范围检查](../../platforms/bounds.rs)，覆盖帧完整性、对齐、地址加法溢出和栈间元数据。ARM 初始帧和异常帧共用检查，IA-32 入口同时校验当前任务编号，异步写回按所属槽检查。检查发生在汇编已压栈之后，无法阻止先前栈溢出造成的写入。
2. [共享堆](../../platforms/arena.rs) 从 ARM 目录移出。控制流进入时保存 PRIMASK 或 IF，退出恢复原值。前提是单核、无 NMI 或故障路径堆访问、临界区不递归分配且 panic 不展开。用户缓冲只在任务挂起并完成范围验证后借给接收方。
3. IA-32 仅保存通用寄存器。原版静态库、探针及预编译 core 中存在 XMM 指令，出现在调度初始化、接收线程创建和格式化等函数。只给应用入口传禁用 SSE 的选项无法约束全部链接输入。统一库与入口的目标选项，并启用整程序 LTO、单代码生成单元。[构建检查](../../tools/ia32_abi.py) 线性解码完整 .text，拒绝无法完全解码或命中浮点及 SIMD 指令特征的镜像。用 xorps 和 fld1 校验检测器。原始 P1 每镜像命中 163–180 条，重建的 P1、P2 各七个镜像均为零。这是已测二进制的检查，不代表所有指令、外部代码或运行路径的形式化证明。
4. UART 测试之前依赖 Rust 符号中的模块路径。改用稳定的 tt_idle 标记，保留老镜像识别。原版 C++ 格式化演示两次等待 EMPTY 超时。[Actuator 快照](../../results/architecture-p2/demo-timeout/actuator.regs) 显示异常 22、PC 0x644、R0 0x90、R3 0。对应 [ELF](../../results/architecture-p2/demo-timeout/actuator.elf) 的 0x642–0x646 循环读取 PL011 FR 并检测 RXFE，采样时中断处理程序正在等待第一个字节。这解释当时卡住的位置，不能单凭该快照确定触发中断的完整时序。保留原版演示和失败记录。允许在独立副本对格式化演示应用已有 UART、空闲任务修复，修正版和 Rust 严格模式不发填充帧。未改作者仓库。
5. P1 两个审计工具都曾写 modules.csv，导致模块统计与 unsafe 报告互相覆盖。P2 分别保存 [模块统计](../../results/architecture-p2/audit/modules.csv) 和 [unsafe 明细](../../results/architecture-p2/audit/unsafe.csv)，两者均复核。按同一词法脚本，unsafe 关键字所在行 58→58，块覆盖行 63→55，全部覆盖行 103→89。新脚本枚举移植文件的上限，其余新增文件默认不允许 unsafe。统计包括组装入口、移植层和通用库，不含汇编、链接器和外部代码。函数拆分会改变覆盖行数，不据此声称可信计算基缩小。

### P2 资源对照

[逐项数据](../../results/architecture-p2/delta.csv) · [IA-32 同参数对照](../../results/architecture-p2/controlled.csv) · [指令与哈希](../../results/architecture-p2/ia32-abi.csv)

复用固定 P1 提交的已验哈希镜像作为历史基线。P2 重新构建 20 个镜像，按相同的 ELF 布局和 RAM 快照解析方法计算 73 项指标。ARM 两版编译选项一致。13 组 Flash 增加 34–72 B，另外 46 项均不变，包含静态 RAM、预留栈以及实际有快照的 MSP、PSP 水位。六种生命周期负载的配置和堆记录一致。

| Cortex-M3 | Flash P1→P2 | 静态 RAM | MSP 水位 | 最大 PSP 水位 |
|---|---:|---:|---:|---:|
| Monitor | 5697→5731 | 72 | 168 | 280 |
| Actuator | 4999→5035 | 72 | 104 | 184 |
| Gateway | 7376→7412 | 120 | 320 | 256 |
| Gateway fmt-http | 10548→10584 | 120 | 320 | 432 |

IA-32 另外从 P1 提交干净导出源码，保留 P1 的 Rust、汇编和链接脚本，用 P2 驱动重新编译并执行 v86，对照相同编译参数下的资源变化。下表以 B 为单位，文件段和装载后占用分别汇总 PT_LOAD 的 p_filesz 和 p_memsz。

| 配置 | 原 P1 文件段 | 同参数 P1 文件段 | P2 文件段 | 同参数文件段差值 | 同参数装载后差值 |
|---|---:|---:|---:|---:|---:|
| kernel | 11898 | 7493 | 7513 | +20 | +20 |
| Monitor | 10766 | 6510 | 6674 | +164 | +164 |
| Actuator | 10130 | 3401 | 3533 | +132 | +140 |
| Gateway | 9446 | 5775 | 5843 | +68 | +68 |
| lifecycle | 14618 | 12941 | 13025 | +84 | +84 |
| dynamic | 32558 | 27345 | 27377 | +32 | +32 |
| retained | 32734 | 27489 | 27537 | +48 | +48 |

P1 自身更换构建参数可减少 1677–6729 B 文件段。相同参数下，P2 的文件段增加 20–164 B，包含帧边界校验、移植层路径和代码布局变化，未逐项消融。模拟器往返时间只作运行记录。本轮未重测逐指令活动栈、实板功耗和硬件时延。

### P2 验收与重建

[日志摘录](../../results/architecture-p2/acceptance/checks.txt) · [原版行为对照](../../results/architecture-p2/audit/cases.csv) · [应用输入](../../results/architecture-p2/acceptance/accept-apps/workload.json) · [移植结果](../../results/architecture-p2/acceptance/ports/summary.json)

- 格式检查、Clippy、工作区默认、alloc、全特性和根包 fmt-http 均通过。四轮累计 192 次用例通过，包含重复用例。16 次独立构建检查和外部工程在三个目标的编译通过。[主机测试](../../tests/platform.rs)逐字节检查帧边界、接收中断屏蔽和两套 256 向量分类。9 组合法对照编译通过，对应反例均被拒绝，包括新增的向量冲突。
- 原版 C++ 24 组调度组合、24 项行为探针、2/4 任务 FIFO、生命周期对照通过。两种格式化方式各检查 532480 个输入。ARM 的严格串口、三板联动、Print.c 对照、RAM 向量替换、启动地址和六种生命周期配置均通过。未修正 C++ 演示单列为已知失败，修正版完整通过。
- IA-32 两套同参数镜像均通过陷入返回、Ring 3、PIT、串口、生命周期、动态分配和回收。FreeRTOS 与 Zephyr 重建，连同 IA-32 共九个应用镜像逐个核对哈希，三个系统均通过协议边界、三板控制器和各 1000 次 Gateway 请求。
- 历史验收、移植、旧快照和 IA-32 资源记录回放通过。历史归档保留原始结果，不计入本轮新测。

只复核归档用 python tools/p2.py check。需要 pyelftools 和 Capstone。完整重建继承下方 P1 环境与通用测试命令，P1 的 baseline、capture 和带 --p1 的命令仅在 P1 提交运行。P2 按以下步骤执行。建议在独立检出运行，写入模式会更新 P2 归档。

~~~powershell
cargo fmt --all --check
cargo clippy --workspace --all-targets --all-features --offline --locked -- -D warnings
cargo test --workspace --offline --locked
cargo test --workspace --offline --locked --features alloc
cargo test --workspace --offline --locked --all-features
cargo test --features fmt-http
python tools/p1_workspace.py
python tools/reproduce.py --offline --corrected
python tools/cpp.py --uart
python tools/acceptance/applications.py
python tools/parity.py --corrected
python tools/assembly/run.py
python tools/round12/compare.py
python tools/acceptance/run.py
python tools/checks/negative.py
python tools/checks/wire.py
python tools/unsafe_audit.py
python tools/audit/run.py --host
python tools/rtos_build.py
python tools/ports.py
python tools/p2_baseline.py
python tools/round12/arm.py --p2 --write
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/p2.py capture
python tools/p2.py check
~~~

本次复用了未更改的 C++ UART 和 eval 对照镜像，分步构建后使用 --built 运行 reproduce 和 parity。原始格式化演示可单独通过 python tools/cpp.py --demo 和 python tools/board.py demo 10 复测。P2 的 capture 只更新配对镜像和资源表，acceptance 子目录是各工具输出摘录。P3 接下来从现有入口提取应用与应用接口。

## 2026-12-22 · P1 工程结构

[分阶段计划](PLAN.md) · [根包](../../src/lib.rs) · [构件依赖验收](../../tools/p1_workspace.py) · [实验归档](../../results/architecture-p1/environment.json)

基线为 main 的 ad77ef9d2fe47e25de93db5ba83b12c7c1a23e56。工作树为 tinkertoy-rs-architecture，分支为 refactor/component-architecture。独立于 research/route-a。P1 要验证的是通用库可以单独编译、被外部工程直接选择，同时原有应用和实验仍能运行。

### 代码边界

| 包 | 职责 | 直接依赖（省略 tt-） |
|---|---|---|
| tt-foundation | BitVector | 无 |
| tt-interfaces | Id、Priority、State | 无 |
| tt-scheduler | 内核调度状态、策略和调度组装 | interfaces |
| tt-memory | 内存算法、堆和覆盖存储 | foundation |
| tt-task | 任务、控制器和属性 | interfaces、memory、scheduler |
| tt-execution | 运行时执行机制 | interfaces、scheduler、task |
| tt-event | 事件注册与派发 | interfaces |
| tt-services | 格式化与通信协议 | 无 |
| tinkertoy-rs | 旧模块路径重导出、特性转发、原有主机示例支持 | 六个功能库 |

每个库保留 no_std 和 forbid(unsafe_code)。构件以功能和状态所有权划分，同一库内可以保留多个替换策略。共享类型只有一个定义，避免用同名结构体在库之间转换。任务属性相关实现随任务库维护，满足 Rust 的孤儿规则。Fresh 的消耗操作跨包可用，构造仍受限，非法构造触发 E0423。库级禁用 unsafe 不覆盖平台入口及汇编，亦不能证明跨构件协议正确。

旧入口经根包访问六个功能库。外部样例由测试临时创建，只声明 memory、scheduler 和 task 三个直接依赖。P1 保留 examples/board 与 ia32 的业务、设备和装配逻辑。P2 提取平台，P3 提取应用，P4 建立独立系统工程。尚未验证所有系统均可脱离根包。

### 问题与处理

- 旧探针用 rustc 直接编译 src/lib.rs，无法解析跨包依赖。改为由 [workspace.py](../../tools/workspace.py) 从本次 Cargo 编译的 JSON 消息获取准确的 rlib，并传入依赖搜索目录。静态和 alloc 版本按参数区分。工作区排除 target，防止归档基线被当前工作区接管。
- 旧 smoke 测试并发覆盖同名镜像，启动时还存在固定延时。改为每次创建临时目录，Rust Gateway 通过 QMP 确认进入等待状态再发送请求。修复后重复三对并发运行均通过。
- R9 和 SysTick 对照工具依赖单包布局。历史构建绑定对应提交及当时的 IA-32 驱动，避免把 P1 文件混入历史对照。现版依赖验收单独运行。旧归档保留，历史测试的回放不计作 P1 新测。
- 跨包路径进入 IA-32 只读段。保留原始构建结果，另做路径控制实验，见后文。

### 回归记录

| 项目 | 结果 |
|---|---|
| 工作区 | fmt、Clippy、默认、alloc、全特性测试通过。9 个包依赖检查、8 个库在两目标共 16 次独立检查通过。下游工程在主机、Cortex-M3、i686 编译通过 |
| 对照与错误路径 | 原版 C++ 调度对照 24 组、行为探针 24 项、2/4 任务 FIFO、生命周期和内存对照通过。8 组有效配置编译成功，对应反例均按预期拒绝 |
| 通信与应用 | 两种格式化路径各 532480 个输入，均接受 41333 个、拒绝 491147 个。干湿边界、阀门、缺水、补水、ACK、分片、突发和非法报文通过 |
| Cortex-M3 | QEMU 默认三应用、格式化、栈实验构建、六种生命周期配置、原版对照和扩展测试通过 |
| IA-32 | v86 启动、陷入返回、定时器、串口、三应用、回滚、抢占、阻塞唤醒、动态与保留策略通过 |
| 安全边界 | 旧基线与 P1 按审计脚本均为 58 行 unsafe 标记、63 个块、103 行覆盖。统计范围见 [审计脚本](../../tools/unsafe_audit.py)，不等于安全证明 |
| 扩展移植 | FreeRTOS 和 Zephyr 重新构建三个应用。与 IA-32 分别跑边界、分片、突发、二进制载荷、控制器联动和 1000 次 Gateway 请求。用摘要哈希核对 IA-32 三应用和路径控制组使用相同镜像 |
| 历史回放 | acceptance/verify、verify_ports、verify_archive 两套归档、ia32_metrics 均通过 |

[日志摘录](../../results/architecture-p1/acceptance/checks.txt) · [行为对照](../../results/architecture-p1/audit/cases.csv) · [词法统计](../../results/architecture-p1/audit/modules.csv) · [FIFO 对照](../../results/architecture-p1/acceptance/matched/metrics.json) · [应用负载](../../results/architecture-p1/acceptance/accept-apps/workload.json) · [移植结果](../../results/architecture-p1/acceptance/ports/summary.json)

### 资源结果

[73 项配对指标](../../results/architecture-p1/delta.csv) · [镜像及快照校验](../../results/architecture-p1/images.json) · [IA-32 分段](../../results/architecture-p1/ia32-sections.csv)

Cortex-M3 共 13 组镜像，59 项数值一致。以下列出常规负载，数值为两版共同结果，单位 B。Flash 计入初始化数据，静态 RAM 排除 .stacks。MSP、PSP 是基于填充值的栈水位，PSP 取各用户栈最大值。stack-exp 组只比较静态布局。

| 镜像 | Flash | 静态 RAM | 预留栈 | MSP | 最大 PSP |
|---|---:|---:|---:|---:|---:|
| Monitor | 5697 | 72 | 1040 | 168 | 280 |
| Actuator | 4999 | 72 | 1040 | 104 | 184 |
| Gateway | 7376 | 120 | 4160 | 320 | 256 |
| Gateway fmt-http | 10548 | 120 | 4160 | 320 | 432 |

IA-32 取各 PT_LOAD 的 p_filesz、p_memsz 之和，分别表示文件中装载段大小与装载后占用，单位 B。下表采用路径控制组。装载后占用包括代码、零填充和对齐，不能直接等同 Cortex-M3 静态 RAM。

| 镜像 | 文件段 main → P1 | 差值 | 装载后 main → P1 | 差值 |
|---|---:|---:|---:|---:|
| kernel | 11890 → 11898 | +8 | 38722 → 38722 | 0 |
| Monitor | 10766 → 10766 | 0 | 41694 → 41694 | 0 |
| Actuator | 10130 → 10130 | 0 | 41058 → 41058 | 0 |
| Gateway | 9434 → 9446 | +12 | 52690 → 52702 | +12 |
| lifecycle | 14610 → 14618 | +8 | 58010 → 58010 | 0 |
| dynamic | 32586 → 32558 | −28 | 76932 → 76912 | −20 |
| retained | 32714 → 32734 | +20 | 77060 → 77088 | +28 |

首次直接编译的 [原始指标](../../results/architecture-p1/original.csv) 和 [原始分段](../../results/architecture-p1/ia32-original-sections.csv) 显示 Gateway 的 .rodata 增加 144 B。检查字符串发现 panic 源位置包含绝对目录及跨包相对路径。两个工作树目录长度不同。两侧均通过 [路径映射](../../tools/image_paths.py) 将源码路径映射至稳定前缀，保留包名以便诊断。基线仅在导出副本的驱动中加入相同选项，内核源码未改。两侧均重跑 v86。控制后 Gateway 只读段增加 12 B，代码段不变。dynamic 代码段减少 64 B、只读段增加 36 B。其余配置代码段不变。静态体积的差异不能推断执行时间。原始组保留 CSV，镜像归档以路径控制组为准。

本轮使用模拟器和主机工具，未测实板功耗、硬件时延，未重新采集逐指令活动栈轨迹。历史活动栈结果不作为 P1 水位数据。汇总数据覆盖选定配置，不能外推所有构件组合。

### 复核与重建

仓库根目录运行。先用 python tools/p1.py check 离线从归档重算表格并核对哈希、策略输出和负载次数。需要仓库已有的 ELF 解析依赖。复建应使用独立检出，按 [项目说明](../../README.md) 准备工具链、原版源码、模拟器、v86 和 RTOS 依赖。baseline 会拒绝覆盖已有 target/p1-base。capture 和带 --write 的命令会更新对应实验文件。

~~~powershell
cargo fmt --all --check
cargo clippy --workspace --all-targets --all-features --offline --locked -- -D warnings
cargo test --workspace --offline --locked
cargo test --workspace --offline --locked --features alloc
cargo test --workspace --offline --locked --all-features
python tools/p1_workspace.py
python tools/p1.py baseline
python tools/reproduce.py --offline --corrected
python tools/cpp.py --uart
python tools/cpp.py --demo
python tools/acceptance/applications.py
python tools/build.py --stack-exp
python tools/build.py --probes
python tools/ia32.py
python tools/parity.py --built
python tools/assembly/run.py
python tools/round12/compare.py
python tools/acceptance/run.py
python tools/checks/negative.py
python tools/checks/wire.py
python tools/unsafe_audit.py
python tools/audit/run.py --host
python tools/rtos_build.py
python tools/ports.py
python tools/round12/arm.py --write --p1
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/p1.py capture
python tools/p1.py check
python tools/acceptance/verify.py
python tools/verify_ports.py
python tools/verify_archive.py
python tools/verify_archive.py 2026-12-18-ia32
python tools/ia32_metrics.py
~~~

本次单独完成构建后用 reproduce.py --offline --corrected --built 重跑功能回归。要重做路径因素实验，在临时检出中进入 target/p1-base 运行 python tools/ia32.py，返回根目录运行 python tools/ia32.py --original-paths，再执行 capture。恢复路径控制组用 python tools/p1.py baseline-pc 和 python tools/ia32.py 后重新 capture。acceptance 子目录为当次各独立工具输出摘录，不由 capture 覆盖。
