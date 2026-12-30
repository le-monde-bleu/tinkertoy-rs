# Tinkertoy Rust 复现追踪

## 2026-12-23 · 论文实验集成 R28

[归因与优化](docs/paper/R28.md) · [实验追踪](docs/paper/TRACKING.md) · [安全不变量](docs/route-a/INVARIANTS.md)

在 research/paper-integration 上以 R27 为基线，压缩票据和凭证布局，双客户端直接构造。ARM 双客户端抢占契约版 Flash 4188 → 3672 B，任务栈水位 616 → 416 B，预留不变。相对带队列手写版仍高 12.74% 和 33.33%。IA-32 装载段文件量 5883 → 5819 B。两平台 18 组 59 条回归命令通过。记录 Pipeline 格式化增量与历史 C++ 原样灌溉的两次超时。

## 2026-12-23 · 论文实验集成 R27

从 [c0cd8ac](https://github.com/le-monde-bleu/tinkertoy-rs/commit/c0cd8ac0389da9dfae55942e7881b588b7729973) 的干净检出复建。两平台 18 组 59 条回归命令成功，正式 60 次启动共 6960 帧与 R26 逐帧一致。五组主对照资源一致。原版灌溉超时次数有波动，补测定位到空 FIFO 中断重入。保留镜像差异与历史数据，不承诺全库二进制一致。

[验收报告](docs/paper/R27.md) · [复建图表](results/paper/r27/figures.html) · [证据索引](results/paper/r27/index.csv) · [安全台账](docs/route-a/INVARIANTS.md)

## 2026-12-23 · 论文实验集成 R26

R25 已推送至 research/paper-integration 的 e84daba。R26 在临时框架比较同一双客户端服务，生产内核未变。两平台 18 组 59 条命令通过，正式 60 次冷启动共 6960 次交互。消融复现跨域误交付和过早回收状态。集中式实现也通过，尚无更换 FIFO 时减少修改或错误率的证据。

[R26 报告](docs/paper/R26.md) · [追踪](docs/paper/TRACKING.md) · [台账](docs/route-a/INVARIANTS.md) · [资源](results/paper/r26/matched/resources.csv)

## 2026-12-23 · 论文实验集成 R25

基于已推送的 R24 提交 0e76bee，验证构件替换与跨构件安全不变量的关系。两平台完成 16 个合法替换和 4 个故障配置，修复暂存拒绝与错误确认。主机探针区分调度器违约、设备违约和旧槽号误用。双平台回归与断言开销对照通过。

[R25 报告](docs/paper/R25.md) · [集成追踪](docs/paper/TRACKING.md) · [安全不变量](docs/route-a/INVARIANTS.md) · [组合数据](results/paper/r25/switch/matrix.csv)

## 2026-12-23 · 论文实验集成 R24

R23 已推送至 research/paper-integration，提交 37fbfad。R24 新增 EdgeControl 感知、告警、执行确认与恢复闭环。单、双客户端和协作、抢占两种模式在 ARM、IA‑32 上交叉验证，八个配置全部通过。设备与执行器采用仿真，时间由独立控制端驱动。

[R24 报告](docs/paper/R24.md) · [集成追踪](docs/paper/TRACKING.md) · [安全不变量](docs/route-a/INVARIANTS.md) · [闭环数据](results/paper/r24/edge/matrix.csv) · [同路径对照](results/paper/r24/layout/layout.csv)

## 2026-12-23 · 论文实验集成 R23

从已推送的 R22 提交 0f97561 继续。抽取 tt-interfaces 和可选 tt-contracts，接入 Thermal 和 Urgent，Sampler 脱离根包。完成两个独立角色的两平台组装、18 组完整回归、P7 语义对照与资源归因。独立编译与最终镜像的依赖范围不同。联合控制闭环留到 R24。

[R23 报告](docs/paper/R23.md) · [集成追踪](docs/paper/TRACKING.md) · [安全不变量](docs/route-a/INVARIANTS.md) · [配对数据](results/paper/r23/comparison.csv) · [同路径 IA‑32](results/paper/r23/paired-ia32/delta.csv)

## 2026-12-23 · 论文实验集成 R22

基于 R21 的 ef645df 建立独立分支 research/paper-integration，参照 P7 的 e9db432。完成两个版本的接口对照、依赖分析、历史归档复核、跨版本编译与调度探针以及实验基线冻结。

[分阶段工程方案](docs/paper/PLAN.md) · [R22 接口与实验报告](docs/paper/R22.md) · [集成追踪](docs/paper/TRACKING.md) · [冻结清单](results/paper/r22/pins.json)

## 路线 A R21 · 统一构件模型与底层 TOML 组装

2026-12-22，基线 R20 `49097d2`。见[设计、异常处理与测量](docs/route-a/R21.md)、[原始数据](results/route-a-model/)和[安全不变量 M1–M6](docs/route-a/INVARIANTS.md)。

- 六种角色共用依赖和状态所有权模型。新增 lifecycle 配方，组装任务栈分配器、全局堆、就绪队列、调度策略、事件处理、属性、初始化和终结机制。保留平台固定栈布局及原角色配置边界。
- ARM QEMU 和 IA-32 v86 共 15 对新配方通过。静态与反馈调度在时间片到期后产生不同次序，两平台一致。拒绝 20 个反例。完整回归 59 条命令通过。
- R20 同配置 194 项中 188 项未变。IA-32 dynamic、lifecycle、retained 文件分别变化 −168、−16、+184 B，ARM 对照资源值不变。新配方中伙伴树用于任务栈和用于全局堆的开销方向相反。
- 复核入口为 `python tools/route_a/regress15.py --r21 check`。新配方采用确定性 Tick，未验证异步抢占延迟和实板行为。

## 路线 A R20 · 统一平台与构件组装

基线为已推送的 R19 42d8a69。见[架构与复现](docs/route-a/ARCHITECTURE.md)、[开发指南](docs/route-a/DEVELOPER.md)、[原始数据](results/route-a-architecture/)和[安全不变量](docs/route-a/INVARIANTS.md)。

- src 按系统、任务、调度、存储、合同和服务归类。ARM、IA-32 和共享适配归入 platforms。应用进入 apps，五个独立模块移入 components。SDK 配置目录统一驱动构建和实验类型选择。
- 新 Pipeline 直接组合注册表、任务控制器、调度器、队列和存储池。跨平台 10 对配置业务轨迹相同。外部队列另行通过两端测试，非法配置及缺失 trait 被拒绝。
- 修复 IA-32 Sampler 的 PIT 被屏蔽和 Actuator 连续命令可能滞留的问题。56 条回归命令通过。194 项资源指标有 17 项变化，详见分平台对照。保留 IA-32 开销增加及 Gateway 波动。未测实板。
- 新入口为 `python sdk/compose.py catalog`，复核命令为 `python tools/route_a/regress15.py --r20 check`。旧记录的文件位置和提交按当时源码解释。

## 2026-12-22 · 路线 A R19 仿真验收与交付

R18 已提交并推送到 research/route-a 的 ebb4d86。R19 按可用设备条件完成[仿真交付](docs/route-a/R19.md)，附[论文实验材料](docs/route-a/R19-paper.md)、[原始归档](results/2026-12-22-delivery/)和[安全不变量](docs/route-a/INVARIANTS.md)。本机与虚拟机均未发现可用实板，硬件时间、真实设备停止和能耗未测。

- 完整回归及归档复核共 52 条命令通过。18 次额外 QEMU 启动覆盖两种实现、三种协议和三种迟到条件。36 个恢复用例均拒绝旧值并交付新值。统计 UART1、SysTick 和 SVC 的完整异常段。
- 194 项资源指标、40 行构件对照、20 组串口和 34 个归因镜像未变化。IA-32 原始摘要差异定位到临时目录及符号表。Gateway 复验观察到常量排列与 4 B 波动，保留 288 B 历史任务栈峰值。
- 新增 `python tools/route_a/regress15.py --r19 check`。工具统一选取阶段和对照归档。正确手写方案同样通过，贡献限定为系统实现与可复现实证。

## 2026-12-22 · 路线 A R18 归因评估

R17 已推送到 research/route-a 的 3164739。以该提交为基线完成[归因评估](docs/route-a/R18.md)，[实验归档](results/2026-12-22-attribution/)和[安全不变量](docs/route-a/INVARIANTS.md)同步更新。生产代码保持不变，按相同服务范围分开比较原版 FIFO 和 UART 所有者。

- 全部 49 条分组命令通过。194 项资源指标、40 行构件对照及 20 个 UART 配置未变化。Gateway 独立包首次多 4 B Flash、最大任务水位多 32 B，三次重建未稳定重现，保留 288 B 观测峰值。
- 18 组差分共 4,718,592 次历史比较无差异。规则表与 Endpoint 六对 ELF 一致。单槽通用实现比手写实现多 554–634 B Flash。四个提前复用负例均把旧值交给新请求。
- 新增工具位于 tools/route_a/attribution 和同目录上级的 *18.py。完整复现用 `python tools/route_a/regress15.py --r18`，离线复核追加 `check`。R19 需保留手写和规则表强基线，区分正确性、开放接口及资源成本。

## 2026-12-22 · 路线 A R17 独立开发验收

R16 已推送到 [f82b06e](https://github.com/le-monde-bleu/tinkertoy-rs/commit/f82b06e2f1080eaa5eb785d2bb4f09988b988a29)。新增[独立开发指南](docs/route-a/DEVELOPER.md)、[公共接口](src/app.rs)、四个应用包、可替换缓冲池模板和统一清单工具。详见 [R17 验收报告](docs/route-a/R17.md)、[D1–D6](docs/route-a/INVARIANTS.md)与[实验归档](results/2026-12-22-developer/)。

在临时 Git 检出之外新建峰值应用与位图池，修改三个生成文件和两个清单字段。框架 58 个输入文件哈希不变，7 个非法用例均被拒绝。21 次 ARM QEMU 对照通过。同一 Cargo 配置下，相对 R16，Monitor、Actuator、Gateway、采样器独立包的 Flash 分别变化 −68、0、0、+67 B，静态 RAM 和栈水位相同。原有 ARM、IA-32、C++ 及历轮回归通过。验收为自动化开发任务，未招募独立开发者，不据此估算工时。

## 2026-12-22 · 路线 A R16 有界 IPC、定时器与 UART

R15 已推送至 [4b5c5ac](https://github.com/le-monde-bleu/tinkertoy-rs/commit/4b5c5ac7cea6c93f26a202a4402544eceb6e86fa)。[R16 报告](docs/route-a/R16.md)和[台账 I1–I6](docs/route-a/INVARIANTS.md)记录 UART 接收中断、SysTick 和 SVC 消费者之间的交互。复用按双客户端共用一条链路解释，双缓冲复用需要允许两个在途等待。24 组中 20 组 QEMU 运行通过，4 组缺少响应身份，编译拒绝。首轮发现立即读取可能早于首个 tick，已增加有界读取并复核 942 对收发帧。OneShot 违反唯一终态假设仍会误投，保留反例。

初次基线脚本误选旧提交，修正后从 R15 重新构建。原 194 个可比资源数值和 40 个构件探针 Flash 不变。新交互镜像 Flash 2583–2825 B，静态 RAM 56/64 B。原有主机、ARM、IA-32、C++、模块和生命周期回归通过。[实验归档](results/2026-12-22-interaction/)保留决策表、运行轨迹、RAM、ELF 和复核记录。当前验证限于软件模型和 QEMU，未测实板 DMA。

## 2026-12-22 · 路线 A R15 完整模块替换

R14 已推送至 [1f48638](https://github.com/le-monde-bleu/tinkertoy-rs/commit/1f486386ddf18d121fe1a99f0b6b36ebf534d5a2)。[R15 实现与实验](docs/route-a/R15.md)将双任务采样器移入公开库，分别替换注册表、任务控制器、调度器、队列和缓冲池。独立编译五个外部后端，32 组同契约、3 组缩容通过。直接调度差分发现并修复双重非法参数的错误优先级与同级 Wake 选择差异，1,244,160 步重测一致。保留类型正确却反序交付的反例，见 [M1–M6](docs/route-a/INVARIANTS.md)。

[实验归档](results/2026-12-22-modules/)包含 ARM 和 IA-32 干净重建、主机三配置、原 24 组调度、路由、生命周期、C++ 和 v86 对照。16 个默认镜像资源指标不变。同一 R14 探针 Flash +40 B、父任务水位 −160 B。R15 内部全外部相对全内置 Flash −2104 B、任务水位 −276 B。外部任务槽固定且无时间片，结果限于采样器契约。首次板端测试遗漏 Monitor 启动帧，已按 ELF 核对帧后再验证输出。

## 2026-12-22 · 路线 A R14 异步资源生命周期

R13 代码、实验记录和追踪文档已推送到 [d0be399](https://github.com/le-monde-bleu/tinkertoy-rs/commit/d0be399fdcff9b4dea97f3add5f52099c82d5b7d)。R14 保留按值采样路径，增加独占缓冲借用、停写凭证、归还检查与三类复用条件。已接入任务控制器和 ARM 可选探针。见 [R14 实现及对照](docs/route-a/R14.md)、[不变量 L1–L7](docs/route-a/INVARIANTS.md)和[实验归档](results/2026-12-22-lifecycle/)。

三协议 × 两队列共检查 3188646 条长度六序列，无分歧。缺少终态时主动背压，只有在原缓冲返回并可关源时才允许重置恢复。定向覆盖迟到写入、错误归还、重复、丢失、重入及序号耗尽。主机默认和 fmt-http 各 72 项，全特性 74 项，ARM QEMU、IA-32 v86、C++ 对照和原路由矩阵通过。C++ 演示沿用 R13 的 UART 补丁副本。

16 个默认镜像资源指标不变。启用通道后，ARM 客户端探针相对按值传递多用 1234–1334 B Flash。Tagged 每实例含单字节缓冲多 5 B，另外两种协议少 15 B，依赖专用端点及更强的设备约定。独立设备状态改为互斥枚举后比初版少 8 B。当前证据限于单缓冲、串行调用与软件设备。未验证物理 DMA、真实复位屏障或多个在途缓冲。

## 2026-12-21 · 路线 A R13 构件接口与状态所有权

R12 已在 [49bf8d8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/49bf8d882273fdcdc65bcfc5ed3ab1dc2d2ee5d8) 推送至 research/route-a。R13 将 ARM 和 IA-32 事件表及调度状态绑定到同一 Domain，封装 Gateway 任务数组，为采样器引入 RequestDomain。机器层和汇编未改。见[实现与复核](docs/route-a/R13.md)、[安全不变量台账](docs/route-a/INVARIANTS.md)和[归档](results/2026-12-21-owners/)。

五项编译反例错误码符合预期。主机默认与 fmt-http 各 64 项，全特性 66 项。C++ 对照、ARM QEMU、IA-32 v86、24 组调度、22 组路由及 9 组 ARM 组合均已运行。独立记录原版 C++ 打印演示的间歇故障，四次中两次超时，一次快照停在 UART1 中断轮询空 FIFO。独立 demo-uart 仅在构建副本应用已有 UART 修复，严格接收四次通过。未改作者仓库。

与参数化集中管理器对照，FIFO 与优先级两种策略共 524288 条长度六序列未见行为分歧。对象同为 52 B，域方案的 ARM 链接探针多 42 / 24 B Flash。当前证据支持接口约束及复用，尚不支持优于正确封装的集中方案。三应用 ARM Flash 多 66 / 254 / 132 B，静态 RAM 不变，内核活动峰值变化 +8 / +16 / 0 B。IA-32 对应可加载文件多 424 / 348 / 80 B。14 组采样对象首版增加的 4 B 在合并结果归属后消除。R14 继续区分逻辑取消、设备终止和缓冲区归还。

## 2026-12-21 · 路线 A R12 机器边界

基线 [3412d7e](https://github.com/le-monde-bleu/tinkertoy-rs/commit/3412d7ead9316d9bf6d3d2fb01d83d6e97281a76) 已推送至 `research/route-a`。后续按[修订后的 R12–R19 方案](docs/route-a/R12-R19.md)分阶段验证。原先暂缓的是未区分收益来源的全栈改造。R12 先分离机器操作，保留既有策略与应用，给后续替换实验留下可复测的起点。

ARM 拆出应用、服务、机器三层。IA-32 收回应用直接调用的端口访问，异常入口和栈帧读写集中到私有机器模块。两端共用 `src/port.rs` 核查完整保存帧和任务缓冲区，覆盖头部、错位、越界和地址回绕。应用和服务模块由编译器禁止 unsafe。受信任调用点仍须维护暂停、独占、初始化与返回目标等前提。详见[接口、信任假设、失败记录和复核命令](docs/route-a/R12.md)。

对照每版 9 个 ARM、7 个 IA-32 镜像。ARM Flash 少 8–92 B，静态 RAM 和栈池不变，六种生命周期水位和堆记录一致。Gateway 异常路径峰值 64 → 72 B，反汇编显示 handle 减少 8 B，峰值处被调用函数增加 16 B。IA-32 可加载文件字节变化 −16 至 +800 B，静态生命周期增加的 800 B 来自代码与只读数据。保留更完整的检查和开销记录。

回归包括主机、C++ 对照、ARM QEMU 和 IA-32 v86。24 组调度配置一致，路由 16 组等价生成、6 组拒绝、9 组串口交互通过。R10/R11 原有反例及手写对照结论保持不变。未测试实板或 IA-32 逐指令活动栈。[实验归档](results/2026-12-21-machine/)含 ELF、SP 变化、RAM、[资源表](results/2026-12-21-machine/images.csv)和[回归摘录](results/2026-12-21-machine/regression.csv)。R13 优先将创建帧和访问缓冲区的权限与状态所有者绑定。

最终复核见[主机分项](results/2026-12-21-machine/host.csv)和[冷启动记录](results/2026-12-21-machine/cold.csv)。默认、fmt-http、全特性和 release 专项分别通过 55、55、57、8 项，配置之间有重复。一次配对超时后将 Gateway 的 idle 就绪判定扩展至 cpp-uart 和 fmt，三版各三轮冷启动共 9000 次请求全部通过，原日志不足以确定首次超时的唯一原因。归档重放和链接检查通过。

## 2026-12-21 · 路线 A 架构调研与异步取消反证

从 bd4e0e9 继续。TinyOS 发送队列与 Tock UART 复用器说明，局部集中管理可与独立替换下层构件共存。将研究问题收窄到逻辑等待结束、旧通知失效、设备归还缓冲和通道复用条件。接口签名和拓扑之外还需要可核验的设备契约。

新增独立主机探针。私有通道、单在途、终态唯一且必达时，两种队列和两种延迟下延迟复用均通过每组 390625 条操作串。重复终态可导致错收，终态缺失时 1024 次重试均失败。尚未验证 DMA、实物设备或有界时延。未修改内核和原组装规则。

[研究定位与后续方案](docs/route-a/ARCHITECTURE_STUDY.md) · [四类论文与源码证据](docs/route-a/ARCHITECTURE_EVIDENCE.md) · [探针](tools/route_a/retirement.rs) · [结果](results/2026-12-21-routing/retirement.csv)

## 2026-12-21 · R11 补充，构件组装与检查推导

在 `research/route-a` 的 9b0aa87 上增加采样完成与真实裸机事件服务的配对实验。推导器依据连接和人工声明的能力选择预写策略。22 条连接中 16 条通过，6 条因缺少可靠身份或排空条件被拒绝。4 条共享采样路径强制使用局部序号均发生错收。QEMU 上 9 对 Monitor 和 Actuator 镜像通过，含 3 对额外的 SVC 探针。测试镜像修正了先收到启动 DRY、后收到探针标记的顺序问题。默认固件仍开放完整接口。

26 次单字段替换，逐项手填需改 40 个字段，可复用手写表和推导均为 26 个。16 对同语义 ELF 哈希一致。按需裁剪相对完整接口最多省 190 B Flash 和 16 B 静态 RAM，手写同样能获得。**问题有实证，未证明自动推导相对手写表有开发或资源优势，继续暂缓 R12 全面重构。**

[实验报告和复查命令](docs/ROUTE_INFERENCE.md) · [配置及 ELF](results/2026-12-21-routing/policies.csv) · [改动成本](results/2026-12-21-routing/edits.csv) · [契约变化](results/2026-12-21-routing/contracts.csv) · [QEMU](results/2026-12-21-routing/qemu.csv)

## 2026-12-21 · 路线 A，R10–R11 动机验证与最小对照

从 [ad77ef9](https://github.com/le-monde-bleu/tinkertoy-rs/commit/ad77ef9) 继续。R10 保留原有槽位语义，复现错误实例注销、槽复用唤醒及同任务连续读取三个反例。R11 增加可选的 EventOwner 与 Requests，未替换现有板级路径。两种队列、两种模拟源、五种身份或取消策略共 20 组，每组枚举 390625 条长度八的序列。私有通道中局部序号、带域序号和同步排空均无模型偏差。双实例规则层另测每种 16777216 条序列，局部序号在 BAX 三步即可错投，带域序号无偏差。

带域方案相对局部序号增加 144–192 B ARM 探针 Flash、20 B 采样器对象及 4 B 全局状态。53 项主机测试、2 项文档测试通过，ARM 与 IA-32 库检查通过。未测整机和实板。**接口问题成立，现有手段已解决本轮反例，暂缓 R12 全面重构。** 自动组装相对手写配置的优势仍待验证。

[实验、边界与决策](docs/R10-R11.md) · [私有通道](results/2026-12-21-route-a/matrix.csv) · [双实例](results/2026-12-21-route-a/shared.csv) · [ARM 探针](results/2026-12-21-route-a/arm.csv)

## 2026-12-19 · 修复 Monitor 的 SysTick 性能回退

保留 R9 的全部检查，将计数判断移到递增之前。每轮前 15000 次 SysTick 的指令数从 720306 降至 705300，低于 R0 的 705333。普通路径 48→47，投递路径 150→147。三次冷启动均在 5000、10000、15000 次投递。Monitor 的 UART 每次接收增加一条跳转，3 次合计多 3 条。Flash 5697 B、静态 RAM 72 B、启动栈 168 B、活动内核栈 64 B 和用户栈 280 B 均与 R9 相同。unsafe 覆盖仍为 103 行。

详见[修复与验证](docs/SYSTICK.md)及[逐次结果](results/2026-12-19-tick/summary.json)。旧版运行时检查实验固定到 3abd38a，避免重新测量时混入本次修改。

## 2026-12-19 · R0–R9 执行性能、安全机制与编译开销补测

固定 9dd8b9d 和 3abd38a。Monitor 的 SysTick 常见路径从 47 增至 48 条指令，R3 单项已出现，R9 的返回路径多一条 cmp。中位样本的 SysTick 总指令增加 14548 条，其他部分减少 34 条。Gateway 主机转换周期配对中位数下降 24.59%，FIFO 未见稳定加速。ARM 上单独加回调度器状态扫描、重复 UTF-8 验证和旧队列循环分别增加 124、844、32 B Flash。两种目标各 6 对有效构建，时间配对中位增幅约 4%，rustc 峰值工作集约增加 1.8%。结论限于实测配置，不能主张零开销。

详见[补测方法和结果](docs/CHECK_COST.md)、[异常区间](results/2026-12-19-cost/episodes.csv)及[反汇编](results/2026-12-19-cost/tick.txt)。

## 2026-12-19 · R0–R9 运行时检查来源与资源开销

基线 9dd8b9d。常量配置在编译期验证，复用已验证的任务、绑定和接收者，保留动态状态和外部输入校验。ARM Monitor、Actuator、Gateway 分别节省 50、74、796 B Flash，活动内核栈均从 72 降至 64 B。Gateway 最大单项收益来自应用层避免重复 UTF-8 验证。六种生命周期配置启动栈和活动内核栈均未增加。IA-32 七个镜像 PT_LOAD 文件字节减少 8–1136 B。unsafe 覆盖仍为 103 行。

Monitor 全程指令中位数增加 1.85%。保留 R2、R7 负结果、动态策略启动栈回退及串口提前发送失败记录。详见[实验设计、归因和复核](docs/RUNTIME_CHECKS.md)、[单项结果](results/2026-12-19-checks/sizes.csv)和[验证日志](results/2026-12-19-checks/validation.txt)。

## 2026-12-18 · Safe Rust 重构后的资源回归优化

以 514cd33 为基线。ARM Gateway 新增的两个断言字符串占 256 B，保留边界检查并复用串口 PANIC 路径后 Flash 从 8784 降到 8172 B。Actuator 单栈配置省去重复的栈槽计算，handle 少保存一个寄存器且局部栈减少 4 B，活动内核栈从 80 恢复到 72 B。IA-32 精简失败路径并内联 X86Call 参数读写，七个镜像的 PT_LOAD 文件大小各减 64–5436 B，均低于重构前。

逐文件 unsafe 覆盖行和显式块保持 103 行和 63 行。主机、C++ 对照、ARM、IA-32 回归通过，九次 ARM 执行跟踪的活动内核栈均为 72 B，20 次 UART 专项通过。见[定位与设计取舍](docs/OPTIMIZATION.md)、[三版资源对照](results/2026-12-18-opt/comparison.json)、[分项实验](results/2026-12-18-opt/variants.json)和[测试记录](results/2026-12-18-opt/validation.txt)。

## 2026-12-18 · Safe Rust 重构

以 6defedb 为基线，将 IA-32 入口与分派拆开，两个平台共用安全的 UART 切片接收逻辑，收窄栈帧、向量表和堆操作边界。src 保持零 unsafe。含移植层和 IA-32 探针的覆盖行由 285/4309（6.614%）降至 103/4448（2.316%），仅显式块由 73 行降至 63 行。最大变化来自缩短 IA-32 探针的 unsafe 函数。

主机、ARM 和 IA-32 回归通过。ARM 20 次 UART 专项通过，9 次执行跟踪的活动内核栈峰值均为 80 B。Monitor、Actuator、Gateway 的 Flash 分别变化 −246、−234、+528 B，静态 RAM 持平。Actuator 活动内核栈增加 8 B，Gateway 减少 16 B。IA-32 生命周期镜像加载段文件大小增加 1144 B，动态策略堆峰值及分配释放记录不变。

参见[逐模块取舍、资源与复核方法](docs/SAFETY.md)、[计数明细](results/2026-12-18-safe/unsafe.csv)、[资源对照](results/2026-12-18-safe/comparison.json)和[回归记录](results/2026-12-18-safe/validation.txt)。

## 2026-12-18 · IA-32 动态策略补充验收

补齐最终验收中 IA-32 动态堆和动态调度策略的缺口。参见[实现、开销和测试方法](docs/PORTS.md)。原静态应用保留，两种动态生命周期镜像复用 ARM 的 Sparse、Ordered 和板级堆。新增控制器级策略替换接口，调度算法未改。

- v86 各冷启动 3 次。每次先完成 6 轮抢占、阻塞、唤醒和退出，再执行 8 批三任务实验。真实 PIT 的第二个节拍触发时间片到期。共 48 批、144 次工作任务退出，顺序全部符合预期。[串口与堆记录](results/2026-12-18-ia32-dynamic/policies.json)
- 即时回收组堆峰值 208 B，保留空层组 240 B。后者将单次启动的申请次数从 119 降至 44，控制器销毁前驻留 192 B，销毁后两组均归零。验证耗尽后可再次分配整池。
- [回归摘录](results/2026-12-18-ia32-dynamic/validation.txt)含静态 IA-32、1000 次 Gateway 请求、ARM 六种配置和主机测试。[模块清单](results/2026-12-18-ia32-dynamic/audit/modules.csv)沿用原 ARM 统计范围。未在 IA-32 实物机、多核或用户态任务内验证动态堆。

## 2026-12-18 · 最终验收

第十二轮已推送到 [d9edf1c](https://github.com/le-monde-bleu/tinkertoy-rs/commit/d9edf1c1b6461749815ab4b9f3a3bfa58e48c2c0)。[最终验收报告](docs/ACCEPTANCE.md)逐模块列出直接对照、独立验证和未覆盖范围。代表性配置的核心机制复现到此结束。未修改的 C++ 稳定性单独判为失败，保留失败样例。验收未修改 Rust 内核或作者仓库。

- 从空目录导出源码，复用工具和固定依赖，重建 ARM、IA-32、FreeRTOS、Zephyr。修正 Windows 中文路径下 CRT 输出解码。默认和 fmt-http 各 37 项集成测试，全功能 39 项，各加 1 项文档测试。[验证摘录](results/2026-12-18-acceptance/validation.txt)
- [同配置 FIFO](results/2026-12-18-acceptance/matched/metrics.json)两种任务数、各三次冷启动，504 个返回值全部匹配。Rust 均多 12 B 静态 RAM。三个应用采用相同任务栈和 1 KiB 内核栈预算，[与 C++ 修正副本比较](results/2026-12-18-acceptance/accept-apps/apps.json)，Rust 少用 148–156 B 静态 RAM，多用 2495–3992 B Flash，含启动的 MSP 水位更高。
- 重新采集[36 条活动栈跟踪](results/2026-12-18-acceptance/active-final/comparison.csv)和[180 份 RTOS 快照](results/2026-12-18-acceptance/water-archive/stacks.csv)。[UART 专项](results/2026-12-18-acceptance/final-eight/summary.json)中原版 10/20、旧 Rust 12/20、修正 C++ 与当前 Rust 各 20/20。原版标准浇水三次超时，显式 --corrected 两次通过。
- 离线复核运行 python tools/acceptance/verify.py。IA-32 动态策略、真实硬件、FastModel 和全模板枚举不在本次通过范围。

## 2026-12-18 · 第十二轮 按需裁剪、裸机动态策略、任务生命周期与内存管理

基线为第十一轮 0bbcd2d。见[实现映射、故障复现、资源开销和复查命令](docs/ROUND12.md)。

- **组件裁剪**　四槽单层 FIFO 去掉时间片与优先级后从 88 降至 60 字节。[完整 ARM 镜像](results/2026-12-18-round12/arm.json)中，多级去时间片节省 8 字节静态 RAM，单层无时间片再去优先级节省 16 字节。24 种调度组合与原版选择和余额一致。
- **裸机动态策略**　六种 ARM QEMU 镜像通过。替换策略时三个等待任务全部保留。修复立即回收模式仍保留空映射根节点的问题。六轮生命周期中，保留空层让申请次数从 48 降至 5，代价是多驻留 208 字节。
- **任务属性及生命周期**　补充状态、压缩属性、初始化失败回收和动态优先级。六轮父子调度和属性读写与原版探针一致。C++ 状态由探针写入，Rust 自动同步另有[独立测试](tests/round12.rs)。
- **内存管理**　修复 Rust Buddy 选块顺序。未修改的 C++ 在 256 字节池申请 128、128、64 时出现重叠分配。[最小样例和临时补丁](results/2026-12-18-round12/paired.json)与[修正副本的 1340 条对照命令](results/2026-12-18-round12/buddy.csv)分别留档，未修改作者仓库。
- **验证边界**　[回归记录](results/2026-12-18-round12/validation.txt)含默认及全功能测试、ARM、IA-32 v86 和串口实验。动态堆只验证了 ARM 模拟板，未测同构 C++ 整机开销、真机或 FastModel。

## 2026-12-18 · 第十一轮 组件装配能力与裁剪实验

第十轮已推送到 [8a71efa](https://github.com/le-monde-bleu/tinkertoy-rs/commit/8a71efa)。本轮以组件能否独立替换、错误配置能否在编译期拒绝、移除组件后开销是否消失为验收问题。见[原版设计映射、实验方法、修复与范围](docs/ASSEMBLY.md)。

- **装配**　[调度装配器](src/scheduler/assembly.rs)允许按类型分别绑定十类事件。创建时可直接比较两个任务，保留 FIFO 的出队顺序。[控制器](src/controller.rs)可替换调度器、任务属性和分配器，支持仅绑定自身退出。ARM 生命周期示例只选择五类事件，使用固定存储的按需策略工厂。
- **原版对照**　[24 种调度组合](results/2026-12-18-assembly/matrix.csv)中，288 个任务选择点、96 个时间片余额逐项一致。[编译实验](results/2026-12-18-assembly/constraints.csv)中 C++ 和 Rust 各通过一个合法配置，分别拒绝 2 和 6 个非法配置。另复跑了[第十轮 24 项边界观察](results/2026-12-18-assembly/cases.csv)。
- **可替换性**　[18 种 Rust 控制器配置](tests/assembly.rs)共完成 144 轮生命周期。默认和全功能配置分别通过 33 和 34 项集成测试，各另有 1 项文档测试。[验证记录](results/2026-12-18-assembly/validation.txt)包含 Clippy、ARM QEMU、IA-32 v86 和[三应用串口回归](results/2026-12-18-assembly/live.json)。串口 C++ 端沿用修复副本。
- **裁剪**　[ARM 对象布局](results/2026-12-18-assembly/layout.csv)中两版简化任务均为 4、8、12 字节。Rust 四槽控制器删去两项 u32 属性后由 244 降至 212 字节。双事件路径原先保留通用分派，改为按类型内联后，[ARM 探针 .text](results/2026-12-18-assembly/flash.csv)由 1036 降至 622 字节。仅创建时三种写法均为 478 字节且哈希一致。[源码统计](results/2026-12-18-assembly/modules.csv)中 Rust 核心 2092 行，含打印与 ARM 板级 2995 行。
- **边界**　这些结论限于所测组合和工具链。调度槽仍有优先级和时间片字段。动态堆策略仅在主机验证，三应用仍沿用各自调度路径。未证明所有原版配置完全等价或所有配置都可零开销装配。

## 2026-12-18 · 第十轮 内核构件补齐与对照回归

第九轮代码和实验记录已推送到 [ba85fa8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/ba85fa8)。[第十轮逐项核验](docs/COMPATIBILITY.md)记录修改、失败原因、验证边界和复算命令。历史实验保留原结果。

- **直接对照**　修复同级降级和唤醒、非二次幂对齐、固定池请求契约、快速池复用顺序。第九轮九项由四项一致变为全部一致。新增批量唤醒、逐任务时间片、跨字位图及缓冲区打印，共 [24 项观察量](results/2026-12-18-compat/cases.csv)与未改动的作者源码一致。
- **构件补齐**　加入稀疏异构队列、委托链、批量操作、切换前注入、可配置事件容量、外部栈、多参数创建、Buddy 查询和遍历、缓冲区打印、字节转储及可选 RAM 向量表。时间片耗尽时立即重装。IA-32 演示曾在首次 PIT 前提前运行 B，改为唤醒入队、PIT 切换，原断言保留。
- **测试**　[运行记录](results/2026-12-18-compat/validation.txt)含默认和全功能测试、Clippy、ARM QEMU、IA-32 v86。[串口回归](results/2026-12-18-compat/live.json)使用第八轮修复版 C++ 与当前 Rust，各通过 Gateway 1000 次、Monitor 3 次和 Actuator 32 轮。
- **结论范围**　[同口径统计](results/2026-12-18-compat/modules.csv)中 Rust 核心 1709 行，含基础库与 ARM 板级 2612 行。仍保留板端容量、错误返回和显式内存令牌。主机动态策略、作者模板及 C/C++ ABI 的差异见逐项核验，不能以这组测试宣称整个框架完全等价。

## 2026-12-18 · 第九轮 逐模块功能对照与代码量归因

第八轮代码已推送到 [70a1106](https://github.com/le-monde-bleu/tinkertoy-rs/commit/70a1106)。本轮只审计，未改动内核。对照的是作者固定版本源码，保留第七、八轮 C++ 修复副本独立于原版的做法。详见[模块核对、差异证据与复算步骤](docs/KERNEL_AUDIT.md)。

**结论**　Monitor、Actuator、Gateway 的主要运行路径已经验证，但 Rust 尚未完整复现可复用构件库。九组主机对照中，四组结果一致，五组不同。原版指定的抢占处理器在自身降到同级及唤醒同级任务时都选等待者，Rust Multi 默认继续运行当前任务。Rust 还拒绝按 3 对齐，允许不足一槽的固定池请求，FastList 先复用刚释放的块。详见[对照输出](results/2026-12-18-audit/cases.csv)。这些用例专门针对边界，不构成功能覆盖率统计。

| ARM 源码范围 | 作者 C++ | Rust | 相差行数 |
|---|---:|---:|---:|
| 调度 | 1389 | 375 | 1014 |
| 执行、任务、控制器及模块声明 | 636 | 536 | 100 |
| 内存管理 | 791 | 424 | 367 |
| 打印及其余基础库 | 1982 | 228 | 1754 |
| ARM 平台、驱动与三个内核装配 | 2145 | 576 | 1569 |
| 合计 | 6943 | 2139 | 4804 |

沿用上一轮排除应用、测试、CMSIS、链接脚本和 IA-32 的有效物理行口径。核心 2816 对 1335，减少 52.6%，全部源码减少 69.2%。去除原版 479 行整文件重复后为 6464 对 2139，减少 66.9%。[逐文件清单](results/2026-12-18-audit/files.csv)同时给出链接脚本敏感性统计。

- **功能与配置差异**　原版可选队列变体与工厂涉及 413 行，调试工具和缓冲区输出包装涉及 167 行。另有 262 行属于选定的默认关闭分支，不能当作默认运行功能的缺失。还存在批量调度、时间片记账、动态中断向量、线程初始化器和错误语义等未等价项。
- **语言、库与设计差异**　Rust 通过枚举、trait、闭包、移动语义、切片和整数内建方法简化部分实现。共享板级模块、固定容量、减少策略后端及省去 C++ 运行时也会缩短源码。这里统计的是[原版区间规模](results/2026-12-18-audit/bands.csv)，不能推算单纯换语言节约了多少行或补齐功能需要多少行。
- **复核**　在 ba85fa8 运行 `python tools/audit/run.py --host` 可核对[模块统计](results/2026-12-18-audit/modules.csv)、[来源汇总](results/2026-12-18-audit/inventory.csv)及九组实测输出。默认与 fmt-http 测试、UART 和栈归档复算、移植记录核验均通过。后续优先按作者策略增设兼容选项和双端测试，保留已修复的空闲栈与 UART 行为。

## 2026-12-18 · 第八轮 UART1 超时定位与修复

基于[第七轮 33b8eb4](https://github.com/le-monde-bleu/tinkertoy-rs/commit/33b8eb4)。在 xPack QEMU 9.2.4 的 LM3S811EVB 上复现了三条导致主机等待超时的路径。此前仅能看到停机 PC 和异常号。这次同时采集控制端收发、PL011 入队与读出计数、寄存器写入、NVIC 挂起、进入和完成事件，并保存结束时的 SRAM 和寄存器。[逐次摘要](results/2026-12-18-uart/summary.json)和[原始日志及镜像](results/2026-12-18-uart/uart.zip)保留成功与失败样本。以下机制可解释相符的历史停机状态，历史样本没有 UART 日志，不能逐条追认。

### 三种超时的证据

1. **原版 Monitor 与 Actuator 在空 FIFO 上再次等待整帧。** 作者 Main.cpp 预计启用 16 字节 FIFO 后积累 8 字节才产生中断。[QEMU 9.2.4 PL011 实现](https://github.com/qemu/qemu/blob/v9.2.4/hw/char/pl011.c#L309-L321)实际把接收触发值设为 1。拆成 3+5 字节发送时，接收中断读完前三个字节后仍在轮询。后五个字节到达使 NVIC 再次挂起异常 22，当前处理函数已经把它们读走，清除外设中断并不能撤销已经挂起的异常。再次进入时 FIFO 为空，阻塞式 receive 继续等下一帧，无法返回用户任务。cpp-soil-0 的 8 字节全部读完，进入两次、退出一次，停在 0x1f6。cpp-split-0 的干湿两帧 16 字节全部读完，进入三次、退出两次，停在 0x5dc。两者 IPSR 均为 22。Rust 原有接收逻辑会保存半帧并在空 FIFO 时返回，分片测试通过。
2. **旧 Rust Actuator 启动时丢失第一个字节。** make_device 先发栈地址，boot 随后配置 PL011。控制端一收到地址就发送干燥事件。rust-before-immediate-0 中 0x57 入队后才写 LCRH=0x70。[切换 FEN 会重置 FIFO](https://github.com/qemu/qemu/blob/v9.2.4/hw/char/pl011.c#L414-L419)，下一字节 0x46 入队时深度重新为 1。16 字节入队，固件只读到 15 字节，8 字节分组错位，停在空闲线程 0x262，IPSR 为 0。完整启动后再分片则通过。Monitor 共用该初始化顺序，正常用例先等待初始干燥事件，未单独证明其启动窗口必然丢字节。
3. **原版 Gateway 在仍有数据时清掉接收中断。** 连发三条 32 字节请求时，ThreadDispatcher 在完成前一条请求后写 ICR。三次最后写入时 FIFO 分别还剩 8、11、16 字节。[ICR 清除中断状态](https://github.com/qemu/qemu/blob/v9.2.4/hw/char/pl011.c#L442-L445)后，没有新的从空到非空的触发，最终三次都滞留 16 字节。线程停在 0x684，IPSR 为 0。Rust Gateway 按等待者控制接收中断，原有版本也通过连发测试。

### 代码取舍

- [C++ 构建脚本](experiments/tools/cpp.py)的 --uart 选项为三个应用分别创建副本，保留 target/ref、原版 cpp 和第七轮 cpp-fixed。[新接收函数](experiments/tools/uart_rx.hpp)在中断间保留消息和填充位置，不等未来字节。一次最多提交一帧，空中断立即返回。Gateway 有等待线程时保持 RX 中断有效，无接收者时屏蔽，重新入队时恢复。三者均取消接收末尾无条件写 ICR。
- [Rust 板级代码](examples/board/mod.rs)将启动地址通告移到状态安装和 UART 配置完成后，包括栈实验 Gateway。保留原有分片处理和 8 字节协议。修复不依赖延长超时、补发无效帧或重试。协议仍没有任意丢字节后的自动重同步机制。

### 对照实验

下表为通过次数 / 独立冷启动次数。C++ 对照只打开 UART 修复。Rust 旧镜像来自第七轮归档。各组采用相同协议与跟踪配置，Monitor 等待上限 5 秒，其余 1.2 秒。immediate 从连接起不额外延迟，其他组沿用 150 ms 启动等待。分片间隔 40 ms。每次按字节核对响应，失败整次保留。

| 输入 | 原版 C++ | C++ UART 修复 | 旧 Rust | 新 Rust |
|---|---:|---:|---:|---:|
| Actuator 收到启动消息立即发干，再发湿 | 8/8 | 8/8 | 0/8 | 8/8 |
| Actuator 干燥消息分成 3+5 字节，再发湿 | 0/3 | 3/3 | 3/3 | 3/3 |
| Monitor 依次分片发送 65、25、65 | 0/3 | 3/3 | 3/3 | 3/3 |
| Gateway 先三条分片请求，再连发三条 | 0/3 | 3/3 | 3/3 | 3/3 |
| Actuator 正常开关、缺水告警、补水和再开关 | 3/3 | 3/3 | 3/3 | 3/3 |
| 合计 | 11/20 | 20/20 | 12/20 | 20/20 |

这是为触发特定时序安排的实验，比例不能外推到实际设备。另在 Gateway 诊断代码加入空指针保护，重新编译后仅 ELF 符号字符串表有一字节变化，所有加载段一致，[追加连发测试](results/2026-12-18-uart/gateway-check.zip)通过 3/3。

[无插件回归](results/2026-12-18-uart/live.json)中两个修复版各通过 Gateway 1000 次串行请求、Monitor 三条逐字节输入、Actuator 连续 32 轮开关阀（遍历 1 至 7 字节切分点）。C++ 长测同时启用第七轮空闲上下文修复，避免共享栈增长干扰。默认及 fmt-http 各通过 22 项集成测试和 1 项文档测试，ARM Clippy、生命周期、格式化输出和栈地址探针通过。未在 Fast Models 或实物板上验证不同 FIFO 阈值及接收超时中断行为。

### 复算与复测

在仓库根目录运行 `python tools/uart_trials.py`，只需 Python 标准库即可校验归档摘要、CRC、镜像哈希、收发字节、FIFO 计数和分类，并检查修复版无超时。解压后以样本名查阅 meta.json、uart.log、end.regs 和 end.ram。主机动作与设备日志按字节顺序对照，主机时间戳不用于计算设备延迟。

重新采集需要[第六轮环境](docs/ACTIVE_STACK.md)、原版 target/cpp 镜像及[第七轮归档](results/2026-12-18-stack/traces.zip)。以下命令使用新的工作和输出目录，旧 Rust 镜像由[实验脚本](tools/uart_trials.py)自动恢复并核对。调度时序会影响旧版复现次数。

```powershell
python tools/build.py
python tools/cpp.py --uart
python tools/cpp.py --uart --resume-idle
python tools/uart_trials.py --collect target/uart/retest --out target/uart/report
python tools/uart_trials.py --live target/uart/regression.json
```

## 2026-12-18 · 第七轮 空闲上下文恢复与 Rust 内核栈优化

基线为[第六轮 526095c](https://github.com/le-monde-bleu/tinkertoy-rs/commit/526095c)。沿用[执行跟踪口径](docs/ACTIVE_STACK.md)和标准输入，独立栈峰值相加，单位 B。保留原始 C++ 镜像，单独构建修复版。第七轮[逐次结果](results/2026-12-18-stack/summary.json)和[轨迹、寄存器与 ELF](results/2026-12-18-stack/traces.zip)包含 17 条成功轨迹及一次正式长测超时的寄存器快照。第六轮数据未改动。

### 原版 Actuator 为什么每次多占 72 B

1. 启动时 Main.cpp 已经为事件 0 构建空闲上下文。空闲处理函数在 WFI 等待，外层 EventHandlerTrampoline 在 0x1a8 执行 push {r4, lr}，保留 8 B。
2. 唤醒时 Cortex-M3 自动压入 32 B，EventHandlerSwitcher 另存 R4–R11 共 32 B。新事件的入口保存这个 oldStack。处理结束后 SyscallEventHandlerReturn 已将共享栈指针恢复到该位置。
3. 队列为空时调度器选回空闲任务。CooperativeEventHandlerTrampolineContextInjector 只判断 next != prev，因此又在已保存的空闲上下文下面创建入口。异常返回消耗的是新入口，旧空闲上下文的 64 B 和外层 8 B 留在栈中。重复发生在回到空闲任务时，不能按所有 UART 中断或系统调用次数计数。

[修复构建](experiments/tools/cpp.py)只在独立的 Actuator 源码副本替换注入器。启动仍构建一次空闲入口，后续返回事件 0 直接恢复已有上下文，其他事件仍按原条件构建。未改动调度策略、消息、打印或栈大小。

- 对照组连续 4 轮干湿切换，8 次从 WFI 进入 UART 异常时，硬件入栈后 PSP 深度依次为 40、112、184、256、328、400、472、544，用户栈峰值 720。未继续把原版推到 1024 B 边界。
- 修复版连续 16 轮收到 16 次关阀确认，32 次对应深度均为 40，用户栈峰值 216。首次正式长测在 UART 接收处超时（IPSR 22，PC 0x5e4），重启后完成。长测允许在尚未收到任何响应字节时补发无效帧，两个成功长测均未使用。调试期间另有一次试跑超时。栈修复未解决串口时序问题。
- 在包含缺水告警、补水、再开关阀的标准负载中，修复版三次均为 K 84、U 216、合计 300，原版为 84、504、588。与论文表 VIII 的 88、192、280 相比，修复版仍高 20 B。Flash 从 3055 增至 3063 B。修复版属于派生实现，不能替代论文原版。

### Rust 内核栈开销来自哪里

[板级实现](examples/board/mod.rs)分两步修改。先对 print::service 使用 #[inline(never)]，使格式化函数的临时空间不再由每次 handle 调用承担。再直接清零目标用户栈上的 64 B Frame 并写入 PC、LR 和 xPSR，保持 Thumb 位规则。原来的地址、对齐检查和寄存器保存均保留。中间版每项一次，最终版每项三次，最终 K、U 及同时峰值都在三次中一致。

| Rust 应用 | 第六轮 K | 仅分离打印 K | 最终 K | U 前后相同 | 合计变化 | 最终同时峰值 | Flash 变化 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Monitor | 272 | 184 | 80 | 280 | 552 → 360 | 328 | 6043 → 6247 |
| Actuator | 272 | 184 | 72 | 184 | 456 → 256 | 232 | 5335 → 5547 |
| Gateway | 200 | 96 | 96 | 840 | 1040 → 936 | 936 | 8316 → 8264 |

- 第六轮 Monitor、Actuator 的 handle 各保存 36 B 寄存器并预留 100 B。到达峰值时 post 已退栈，frame 另用 32 B 寄存器和 96 B 局部空间，清零函数再用 8 B，合计 136 + 128 + 8 = 272。Monitor 的 0x316 执行 sub sp, #96，0x342 和 0x34c 分别清零 48 和 32 B，再复制字段到用户栈。不能把 96 B 全部算成两个完整 Frame。
- 仅分离打印后，两个应用的 handle 都从 136 下降至 48 B，原有构帧开销仍在。原地初始化后，Monitor 峰值转移到 handle 48 + post 32，Actuator 为 handle 48 + start 16 + 清零 8。Gateway 的峰值发生在阻塞调度路径，handle 从 144 降至 40，Workers::block 和 Kernel::next 分别仍占 40、16 B。运行期未在该路径新建线程帧，因此第二步没有继续降低其峰值。
- 按论文 Tinkertoy 同角色合计对照，最终差值依次为 +68、−24、−208 B。按本地修复版 Actuator 对照，Rust 少 44 B。静态 RAM 仍为 72、72、120 B（不含栈区）。本轮没有缩减栈预留，不能把峰值降幅直接算作已释放的 SRAM。标准工作负载未覆盖任意格式串、启动和故障路径，尤其不应按 96 B 设置内核栈上限。

### 测试和复算

在仓库根目录执行 `python tools/stack_trials.py`，使用标准库核对 SHA-256、CRC、ELF 摘要，回放轨迹并检查空闲深度、内核峰值和用户栈回归。msp_changes 记录首次达到内核峰值前本次异常中的前一条 PC 和 MSP 深度。基线见[第六轮摘要](results/2026-12-18-active/summary.json)和[第三轮镜像摘要](results/2026-12-18-ia32/summary.json)。

准备好原版 target/cpp/actuator.elf 和第三轮工具链后，可用下列命令另行测量。每次指定新的工作目录和输出目录。中间版来自第七轮冻结的 ELF，其源码等价于 526095c 仅给 print::service 添加禁止内联属性。

```powershell
python tools/cpp.py --resume-idle
python tools/build.py
python tools/stack_trials.py --collect --pack --work target/trace/new-seven --out target/new-seven
python tools/stack_trials.py --out target/new-seven
```

默认及 fmt-http 各通过 22 项集成测试和 1 项文档测试。主机和 ARM 四个板级示例的 Clippy 通过，生命周期探针通过六轮抢占、阻塞、唤醒和复用，C 与 Rust 四组格式化输出逐字节相同。Rust 灌溉联动、默认和 fmt-http Gateway 各 1000 次请求通过。重新编译后三个功能镜像的摘要与本轮归档一致。第六轮 36 条轨迹仍可离线复算。打印探针验证功能，未测量所有打印路径的栈上限。

### Fast Models 实验的可行条件

作者的[模型工程 aece7cf](https://github.com/0xTinkertoy/ARM-FastModel-LM3S811EVB-Nano/tree/aece7cf7568fa1697be3a3f593131c7a20d1cc3d)提供 M3Sample.lisa、.sgcanvas、.sgproj 和 README。工程引用 $(PVLIB_HOME)/etc/sglib.sgrepo，默认配置为 Linux GCC 9.3 或 Windows VC2017。LISA 指定 ARMCortexM3CT、50 MHz、64 KiB ROM、8 KiB RAM、UART1 地址 0x4000d000、外部中断 6 及 Telnet 起始端口 6000。运行该工程需要能加载这些组件的 Fast Models 构建环境和可用授权，或者取得兼容的已构建模型及其运行依赖。

本机和 comp-research 的已检查路径中没有找到可用的 simgen 和组件库，仓库检出的版本也没有模型可执行文件。虚拟机根分区剩余约 4.4 GB，未安装软件。没有实际执行许可证检出，不能据此判定机构缺少授权。[Arm 官方说明](https://developer.arm.com/Tools%20and%20Software/Fast%20Models)区分自定义平台构建和固定平台，并提供评估申请入口。同为 Cortex-M3 的其他 FVP 需要重新核对外设和中断映射。取得环境后，应先验证时钟、UART 和中断，再以模型自己的执行跟踪接口采集 MSP、PSP 与异常号。QEMU 插件不能直接加载到 Fast Models。本轮没有生成 Fast Models 数据。

## 2026-12-18 · 第六轮 活动栈执行跟踪与表 VIII 对照

第五轮代码及实验记录已推送至 [1d40e00](https://github.com/le-monde-bleu/tinkertoy-rs/commit/1d40e00)。本轮对第三、四轮的 12 个功能版 ELF 逐个核对 SHA-256，用 QEMU 插件逐指令跟踪栈指针，未改固件。每个组合有三次通过协议校验的独立冷启动。见[采集与离线复算](docs/ACTIVE_STACK.md)、[逐次数据和分项差值](results/2026-12-18-active/comparison.csv)、[各栈峰值和指令位置](results/2026-12-18-active/summary.json)。

### 表 VIII 对照

论文第 XI.D.3 节说明通过执行跟踪分析栈占用，未明确给出采样窗口、空闲栈归属、寄存器保存区及多栈聚合规则。这里按物理栈统计，K 为运行期 MSP 峰值，U 为各 PSP 栈独立峰值之和，包含空闲栈和实际压入栈的上下文。差值取本轮 K+U 减论文 K+U。论文没有 Rust 行，Rust 借用同应用原版作参照。最后一列为同一时刻各栈合计的估计峰值。单位均为 B，三次相同只写一个值。

| 应用 | 系统 | 论文 K / U | 论文合计 | 本轮 K / U | 本轮合计 | 差值 | 同时峰值 |
|---|---|---:|---:|---:|---:|---:|---:|
| Monitor | 原版 Tinkertoy | 84 / 208 | 292 | 84 / 320 | 404 | +112 | 404 |
| Monitor | Rust | 84 / 208 | 292 | 272 / 280 | 552 | +260 | 448 |
| Monitor | FreeRTOS | 112 / 360 | 472 | 80 / 636 | 716 | +244 | 688–700 |
| Monitor | Zephyr | 176 / 592 | 768 | 72 / 504 | 576 | −192 | 456 |
| Actuator | 原版 Tinkertoy | 88 / 192 | 280 | 84 / 504 | 588 | +308 | 588 |
| Actuator | Rust | 88 / 192 | 280 | 272 / 184 | 456 | +176 | 432 |
| Actuator | FreeRTOS | 116 / 412 | 528 | 80 / 656 | 736 | +208 | 708 |
| Actuator | Zephyr | 96 / 584 | 680 | 72 / 504 | 576 | −104 | 448 |
| Gateway | 原版 Tinkertoy | 88 / 1056 | 1144 | 84 / 1208 | 1292 | +148 | 1068 |
| Gateway | Rust | 88 / 1056 | 1144 | 200 / 840 | 1040 | −104 | 1040 |
| Gateway | FreeRTOS | 112 / 1160 | 1272 | 112 / 1140–1196 | 1252–1308 | −20 至 +36 | 1132–1140 |
| Gateway | Zephyr | 96 / 1456 | 1552 | 80 / 1052 | 1132 | −420 | 788 |

### 从轨迹能确认的差异

- 原版的 K 与论文相差 0–4 B，主要偏差在 U。Actuator 第一次开阀、第一次关阀和补水后最后一次关阀的共享栈峰值依次为 208、288、504 B。第 1 条轨迹中，五次从 idleHandler 的 WFI（0x718）进入 UART 异常 22 时，硬件入栈后的 PSP 深度依次为 40、112、184、256、328 B。最后一次关阀时，序号 6883 在 SVC 中观察到 472 B，另有 0x462 指令保存的 R4–R11 共 32 B。相邻空闲唤醒的基线增加 72 B，足以说明窗口长度会影响结果。有限事件序列还不能证明栈会无限增长。下一步应固定输入时序，逐轮检查空闲上下文是否复用。
- 与本机原版比较，Rust 的 Monitor、Actuator、Gateway 合计分别变化 +148、−132、−252 B。Monitor 的 U 少 40 B，K 多 188 B。Actuator 的 U 少 320 B，受上面原版基线变化影响。Gateway 三个翻译栈各从 360 降至 256 B，空闲栈从 128 降至 72 B，K 增加 116 B。按同时峰值比较，Gateway 仅从 1068 降至 1040 B。无法把全部变化归因于编程语言。
- FreeRTOS 的 Monitor、Actuator 将输入线程和空闲栈单列后，余下三条处理栈分别为 416 和 404 B。输入和空闲分别贡献 152+68、180+72 B。Gateway 三次合计为 1252、1288、1308 B，论文值落在区间内。仅累加裸 PSP 峰值，Monitor 第一次得到 500 B，漏掉切换代码通过 R0 压栈的部分。第五轮填充法测得空闲栈 36 B，本轮为 68 B，栈指针覆盖的空间可能含未改写的保留槽位，两轮负载和时序也有差异。
- Zephyr Monitor 的 K 比论文少 104 B。论文将较高开销与共享系统工作队列处理定时工作联系起来，本地采用独立输入和读数线程。Monitor 与 Actuator 均为 144 + 3×104 + 48 = 504 B，Gateway 为 200 + 3×268 + 48 = 1052 B。三者扣除空闲栈后与第五轮应用栈合计一致。单独计入已退出的 main 启动栈会再增加 160 B，本轮排除它。

### 可比性与失败记录

论文使用 ARM Fast Models、50 MHz LM3S811 和 GCC 10.2.1。本轮使用 xPack QEMU 9.2.4、GCC 11.3.1 和 Rust 1.82，Zephyr 使用 LM3S6965EVB，其余使用 LM3S811EVB。原版沿用导出的 C++ 功能镜像，保留应用 sysprintf 调用。为覆盖周期读数，未切换到关闭该路径的栈实验配置。FreeRTOS V10.4.3 和 Zephyr v2.7.6 沿用第四轮 Rust 应用移植。各系统收到相同的应用输入，调度、线程划分、编译器和板级配置仍有差异。论文中原版三个应用合计都最低，本轮按独立峰值之和仅 Monitor 保持这一排序（只比较论文三个系统）。这些数据不足以复现论文的全部数值和排序。

正式采集共 43 次，36 次完成。原版 Monitor 成功 3/7，Actuator 成功 3/6，其余各 3/3。[七次超时](results/2026-12-18-active/timeouts.csv)结束时均在 UART 异常 22 的接收轮询处，Monitor PC 为 0x1f6，Actuator 为 0x5da 或 0x5dc。尚不能确认超时根因。失败后整轮冷启动，不拼接轨迹，表中仅代表成功路径。预实验和事后批量脚本测试另计，后者 Rust Actuator 首次超时后连续三次成功。

## 2026-12-18 · 第五轮 FreeRTOS 与 Zephyr 动态栈水位

第四轮代码和实验记录已推送至 [f414fe2](https://github.com/le-monde-bleu/tinkertoy-rs/commit/f414fe2)。本轮沿用该版本的六个 RTOS 镜像，逐一核对[第四轮 SHA-256](results/2026-12-18-ports/summary.json)，没有重编或在应用内添加测量函数。QEMU 的 GDB 接口负责暂停、填充和启动阶段采样，QMP 负责实验结束时读取完整 SRAM。见[复测手册](docs/PORTS.md)、[采集脚本](experiments/tools/rtos_water.py)与[离线核验](tools/water_report.py)。

### 六个镜像的结果

每个镜像分两组各用 0xA5、0x5A、0xC3 独立冷启动，每组每种填充值一次。下表为六次正式测量的最小值至最大值，单位 B。应用线程列按输入、处理 1、处理 2、处理 3 排列。Monitor 对应读数、干、湿，Actuator 对应开阀、缺水、关阀，Gateway 对应三个翻译线程。应用合计只加这四条栈，空闲线程、Zephyr 主线程和中断栈单列。

| 系统 | 应用 | 四条应用线程栈 | 应用合计 | 空闲 | 主线程 | 中断栈启动期 | 中断栈运行期 |
|---|---|---|---:|---:|---:|---:|---:|
| FreeRTOS | Monitor | 152 / 144 / 136 / 136 | 568 | 36 | — | 128 | 80 |
| FreeRTOS | Actuator | 180 / 140 / 132 / 132 | 584 | 40 | — | 128 | 80 |
| FreeRTOS | Gateway | 240 / 268 / 268 / 268–296 | 1044–1072 | 36 | — | 128 | 80–104 |
| Zephyr | Monitor | 144 / 104 / 104 / 104 | 456 | 48 | 160 | 216 | 72–80 |
| Zephyr | Actuator | 144 / 104 / 104 / 104 | 456 | 48 | 160 | 216 | 48–80 |
| Zephyr | Gateway | 200 / 268 / 268 / 268 | 1004 | 48 | 160 | 216 | 80–104 |

[正式轮逐栈数据](results/2026-12-18-water/stacks.csv) · [按镜像汇总](results/2026-12-18-water/summary.json) · [180 份快照和调试命令](results/2026-12-18-water/snapshots.zip) · [试跑逐栈数据](results/2026-12-18-water/pilot/stacks.csv) · [试跑 90 份快照](results/2026-12-18-water/pilot/snapshots.zip)

**重复测量与边界**　另保留一组三种填充值的 18 次试跑，FreeRTOS Gateway 的运行期中断栈最高达到 112 B。试跑时 GDB 在含中文的路径下无法重读 ELF 符号，断点由 pyelftools 预先解析成绝对地址，均已核对 PC。正式轮直接使用这些地址。两组分开统计。所有应用线程各预留 1024 B，正式轮最大写入跨度为 296 B，出现在 FreeRTOS Gateway 的第三个翻译线程。余下 728 B 只能说明该轮没有观察到标记被覆盖，不能据此设定产品栈上限。

### 测量设计和论文表 VIII 的对应关系

1. **区分启动与运行**。FreeRTOS 的任务栈位于 .bss，在清零完成、创建事件组之前填充。Zephyr 的任务栈位于 noinit，复位前即可填充。FreeRTOS 启动代码使用 MSP，Zephyr 的 reset.S 还将中断栈临时借给 PSP。首次进入 run_task 时确认处于线程模式且 SP 落在应用栈区，保存启动快照，再单独重新填充中断栈。这样可分辨 Zephyr 启动期的 216 B 与随后 48–104 B 的运行期写入。
2. **负载覆盖**。Monitor 先验证初次干告警，再输入 50、51、30、29、65。Actuator 验证开阀、关阀确认、缺水告警和补水后重新开关阀。每次 Gateway 冷启动先发送一条错帧、三条分段请求和三条连续请求，再逐一校验 1000 个正常响应。正式轮六个镜像共 36 次启动，234 条逐栈记录，另有 117 条试跑记录。
3. **解释差异**。论文第 11 页表 VIII 通过执行跟踪统计活动栈。按 Monitor、Actuator、Gateway 顺序，原文 FreeRTOS 的 Kernel/User 为 112/360、116/412、112/1160，Zephyr 为 176/592、96/584、96/1456。本轮从栈顶量到最低被改写字节，包含初始上下文。预留但未写入的栈帧、写入恰好等于标记的字节均可能漏计。四个线程水位的和不能当作某一时刻的实时占用。中断栈也只覆盖部分内核执行路径，系统调用可能在调用线程栈上运行。故不据此重算论文的归一化比值。
4. **研究点**。论文在 Zephyr Monitor 中使用共享系统工作队列处理周期任务。第四轮重建使用独立读数线程和额外的串口输入线程。任务划分与计时处理位置会改变栈使用的归属。后续可在相同板型、负载、编译参数下只替换计时处理方式，同时跟踪线程 SP 和 MSP，检验变化来自任务划分还是框架本身。

## 2026-12-18 · 第四轮三应用跨平台移植

第三轮基线 [70f42d3](https://github.com/le-monde-bleu/tinkertoy-rs/commit/70f42d3) 已推送。第四轮新增 **9 个可运行的应用镜像**，另有独立的 IA-32 生命周期测试。验证入口见[移植手册](docs/PORTS.md)。本轮证据包括[日志](results/2026-12-18-ports/run.log)、[镜像摘要](results/2026-12-18-ports/summary.json)、[原始样本](results/2026-12-18-ports/rtt.csv)和[Zephyr 最终配置](results/2026-12-18-ports/zephyr.config)。

### 逐项核查与实现取舍

| 依据与原有缺口 | 实现 | 实测边界 |
|---|---|---|
| 论文第 VI、IX 节及 Architecture/x86。上轮仅有切换程序 | [事件应用](ia32/app_events.rs)复用 Sensor 与 Valve。Monitor 由 PIT 驱动阈值检测，在父帧下建立抢占帧。Actuator 协作处理开关阀、缺水与确认。COM1 使用 IRQ4 | 三个独立的 v86 实例运行。50、30 保持原状态，51、29 触发转换。验证重复关阀、缺水、补水和 ACK |
| Gateway 原有三个翻译线程只在 ARM 运行 | [IA-32 Gateway](ia32/app_gateway.rs)使用 Workers 和四条独立任务栈。int 255 保存 EAX、EDX 及返回帧。整帧收齐后写回 32，按等待顺序恢复 | 错帧后恢复，分四段发送、三帧连续发送及含零字节和高位字节的负载均通过。协议沿用控制器支持的短选项子集 |
| 论文图 12 的创建与回收 | [IA-32 生命周期](ia32/app_lifecycle.rs)使用与 ARM 相同的 Controller。先尝试非法入口，再启动高优先级子线程 | 六轮创建、抢占、阻塞、唤醒、退出，验证局部数据保留及槽号复用。使用固定栈长和事先允许的入口 |
| 论文第 11 页 XI.D.1 的第三方移植方法 | [FreeRTOS](experiments/rtos/free.c)采用 Event Group，[Zephyr](experiments/rtos/zephyr.c)采用二值信号量并关闭用户空间。相同的 [Rust 任务](experiments/rtos/tasks.rs)调用原有 wire 模块。各自构建 Monitor、Actuator、Gateway | 两套 RTOS 都以真实内核在 QEMU 上运行。版本、板型、输入线程、优先级、缓冲和时钟均为重建时的选择，未取得作者应用工程 |
| EmulationController 联动 | [控制器](examples/controller.rs)按板型核验栈地址范围。[串口桥](ia32/bridge.mjs)把 v86 对接到原控制器 | 三种新增平台均通过自动联动。协议回归另使用相同输入与预期输出，测试不依赖串口日志中的自报成功标志 |

### 空间与时延

每个平台各 1,000 次网关请求。文件字节数取 PT_LOAD 的 p_filesz 总和。应用顺序均为 Monitor、Actuator、Gateway。IA-32 全部段装入内存，未按 MCU 的 Flash 和 RAM 分类。

| 平台 | 文件字节数 B | 扣除栈后的静态 RAM B | 网关 RTT 中位数 ms |
|---|---|---|---:|
| IA-32 / v86 | 12746 / 11986 / 13630 | 不适用 | 3.4382 |
| FreeRTOS V10.4.3 / LM3S811EVB | 3685 / 3677 / 8396 | 664 / 664 / 752 | 5.3876 |
| Zephyr v2.7.6 / LM3S6965EVB | 6208 / 5748 / 10468 | 1072 / 1072 / 1168 | 5.0465 |

不同板型、时钟、串口桥和内核配置影响时延。单轮主机测量只用于记录这次运行，不能据此给系统性能排序。表 VII–IX 的作者原值仍与重建结果分开。

### 失败记录和研究点

1. **输入等待与串口配置**。FreeRTOS 初版在 FIFO 为空时延迟一个节拍再读，[探索轮 1,000 个样本](results/2026-12-18-ports/freertos-polling.csv)的中位数为 129.080 ms。启用 FIFO 和 UART1 接收中断后，接收线程改由任务通知唤醒，降至 5.388 ms。前后同时改变两项设置。进一步检验应分别控制 FIFO 开关和等待方式，记录每帧中断次数、唤醒次数、端到端延迟和 CPU 空闲比例。探索轮仅保留数据，代码已更新到中断实现。
2. **启动时序**。第一次对 IA-32 Gateway 单独采样时首轮接收超时。加入 COM2 首次空闲标志，桥接器在就绪后才提交输入，完整重测通过。COM1 的请求与响应格式不变。
3. **ARM 回归**。原有 Rust ARM 联动有一次已转发湿告警却未收到关阀确认。测试模式下让 Actuator 与 Monitor 一同启用 QEMU 指令计时，连续三次通过。未确定丢失确认的具体原因，正常交互模式保持原时钟。

### 尚未验证

IA-32 三应用在同特权级运行，Ring 3 仍由独立镜像验证。未覆盖任意 PC 外设、分页隔离或全部故障路径。第三方 RTOS 未重建作者的精确编译环境，未测得这两套内核的动态栈水位。Fast Models、实物板以及论文表 VI 的人工行数口径仍未复原。comp-research 仅余约 3 GB，构建和测试均在本机完成。

## 2026-12-18 · 第三轮 IA-32、kvprintf 与实验核查

基线为已推送的 [01f6a59](https://github.com/le-monde-bleu/tinkertoy-rs/commit/01f6a59)。前两轮保留为历史记录。下面的结论对应[本轮日志](results/2026-12-18-ia32/parity.log)、[主实验](results/2026-12-18-ia32/compare.log)和[复核步骤](docs/VALIDATION.md)。

### IA-32 的复现边界

| 检查依据 | 本轮实现与判据 |
|---|---|
| 论文第 VI 节、Architecture/x86 的 GlobalDescriptorTable、InterruptDescriptorTable、GateDescriptor | [引导](ia32/boot.s)安装内核和用户段、异常 0–31 的陷阱门、IRQ 32–47 的中断门及向量 255。实际触发 int3，其他未处理故障输出向量并停机。没有逐个注入全部异常 |
| Context.hpp、Syscall.cpp | 同级保存 pushad 和处理器返回帧，EAX 传服务号并返回结果，EDX 指向任务栈参数。A 传入 41，B 阻塞后 A 检查 42 和 EBP。原来固定地址的参数和手动交换两个 ESP 已移除 |
| [内核](ia32/kernel.rs)与[共享调度器](src/scheduler.rs) | 重映射双 8259，PIT 约 100 Hz。A 唤醒 B 后执行 hlt，只有 IRQ0 令时间片耗尽，B 才能恢复并退出。A 继续执行。COM1 收到 [v86 脚本](ia32/test.mjs)发送的 Z 后，由 IRQ4 确认 |
| 扩展验证 | 上游 Context.hpp 明确限定同级帧。本轮另外加载 TSS，经 iretd 进入 Ring 3，打印 R3:43，检查返回长度和第二次系统调用结果。仍为平坦地址空间，未验证进程内存隔离、任意 PC 外设或三个 ARM 应用在 PC 上的运行 |

### 服务 5 的源码差异与修复

上游三个 Dispatcher 的 kPrintRoutine 取得格式串与 va_list 指针，Debug.hpp 把 kvprintf 映射到 vprintf_。Print.c 虽包含浮点和长整数分支，Print.h 明确关闭浮点、指数和 long long。第一次对照还发现 ARM GCC 的 plain char 为无符号，%hhd 输入 255 时上游输出 255。现有[实现](src/print.rs)保留以上配置，包括禁用的浮点格式只输出说明符、ll 和 j 整数跳过且不消耗参数、左对齐整数忽略精度。支持 d/i/u、x/X、o、b、p、c、s、%%，以及标志、动态宽度与精度、h/hh/l/t/z。stack-exp 移除格式化路径。

[测试调用](tools/print_probe.c)用 ARM GCC 实际建立 va_list，一份交原版 Print.c，另一份经 SVC 交 Rust。四组[原始输出](results/2026-12-18-ia32/print.bin)按原版、Rust 交替排列，字节与长度均相等。另测非法指针、参数缺失、超长输出和整数边界。Rust 增加输出上限及错误码，未穷举所有格式组合。混合测试镜像的内核栈水位为 776 B，包含线程生命周期测试，无法单独归因于格式化。

### 表 VI–IX 与实验差异

[表 VI 逐项清单](results/2026-12-18-ia32/table-vi.csv)列出三套原版内核各八个组件的文件、起止行和差值。按固定源码的非空非注释物理行计数，包含跨行模板、花括号、日志与条件编译指令。ISR 范围覆盖相关中断函数，Startup 取 kmain，Init Tasks 取 initEvents 或 initThreads。三者合计分别为 116、108、182 行，论文为 65、90、122 行。作者未给出逐行标注，不能从这些差值推断开发工作量。Rust 共享代码按[文件清单](results/2026-12-18-ia32/lines.csv)单列。

[功能版测量](results/2026-12-18-ia32/summary.json)与[栈实验](results/2026-12-18-ia32/stack-exp.json)分开记录。下表单位为字节。Demo 使用原版 CMake Demo 的动态分配与格式化打印宏，去除 SIMPLE_PANIC。常规 C++ 沿用上轮关闭打印的构建。

| 应用 | 常规 C++ Flash | C++ Demo Flash | Rust Flash | Rust stack-exp Flash | Rust 静态 RAM（不含栈） |
|---|---:|---:|---:|---:|---:|
| Monitor | 3265 | 6064 | 6043 | 3789 | 72 |
| Actuator | 3055 | 5822 | 5335 | 3117 | 72 |
| Gateway | 4272 | 5676 | 8316 | 6060 | 120 |

**研究点**　打印与 panic 的构建配置可以改变 Flash 排序。当前 Rust 在 Monitor、Actuator 的 Flash 低于 C++ Demo，Gateway 高出 2640 B。Demo 还会输出启动与运行日志，两边调用点不同。要归因，应固定日志调用、panic 和协议实现，再分别切换打印路径测量。现有[三组各 1000 次请求](results/2026-12-18-ia32/rtt.csv)沿用常规 C++、Rust 与 fmt-http，未将 Demo 的十次功能检查放进时延表。

**失败记录**　一次常规 C++ Monitor 等待湿度事件超时，两次 Demo Actuator 分别等待缺水和关阀确认超时。后者快照显示异常 22，PC 为 0x644，不能据此确定根因。完整重跑常规对照通过，Demo Actuator 加入指令计时后也通过。归档保存通过轮次，未将失败轮次混入统计。仍需多次独立运行评估复发率。

**验收**　默认与 fmt-http 各通过 22 项集成测试和 1 项编译失败文档测试。主机与 ARM Clippy 通过。[归档](results/2026-12-18-ia32/hashes.json)核对 36 个文件、12 个栈块头、打印记录、IA-32 日志与 3000 个样本。FreeRTOS、Zephyr 的作者应用和配置仍未取得，Fast Models 和实物板实验未完成。未把 QEMU 或 v86 的结果当作这些平台的测量。

## 2026-12-18 · 第二轮源码核查与补齐

基线为本地 main 的 `a8453f7`。版本锁定与上一轮相同。以下为当前实现，后面的 12 月 17 日记录保留当时状态。范围包括论文第 IV–IX 节机制、公开的三个 ARM 内核与 EmulationController。论文第 XI 节的第三方系统与实验平台另列。

[验收命令](docs/VALIDATION.md) · [板级日志](results/2026-12-18/parity.log) · [功能对照](results/2026-12-18/compare.log) · [空间和时延](results/2026-12-18/summary.json) · [原始样本](results/2026-12-18/rtt.csv) · [栈实验](results/2026-12-18/stack-exp.json) · [镜像及快照哈希](results/2026-12-18/hashes.json)

### 逐项核查

【原文与源码】下表第一列给出检查依据。第二列列出旧实现与本轮改动，最后一列注明验证层次。表中的服务编号 8 至 12 是 Rust 侧的实验选择。

| 依据 | 缺口与改动 | 验证和边界 |
|---|---|---|
| PDF 第 4 页表 II、图 5–6。Scheduler 的 PrioritizedMultiQueue、PolicyExtension 和 TimerInterruptHandler | 旧 Multi 所有层只能先进先出，抢占和时间片统一设定。新增 [Rules](src/scheduler.rs)，按层定序、按事件选择抢占、设置时间片、耗尽降级、重装和入队出队回调 | [feedback_and_per_level_order](tests/parity.rs) 验证三层反馈与唤醒后延迟调度。按序插入最坏线性，未穷举上游所有组合。三款原应用只需单队列 |
| PDF 第 7 页表 III、图 11。TaskControlBlockComponents | 旧 Attributes 占独立字段。新增 [Packed](src/attributes.rs) 与独立标识、优先级、状态接口及可串接初始化器 | 验证 1 字节布局、16 个标识、4 个优先级、状态更新及错误值。为可选构件，未强行替换三个应用的控制块 |
| PDF 第 5 页图 7。FreeListAllocator.hpp | 原先用外置数组推算栈位置。新增 [Heap](src/heap.rs)，对应寻找空块、标为使用中、转换为区域、反向定位、标为空闲、按地址插回并合并。已接入 Monitor、Actuator 及 Gateway 启动 | 与原版使用相同的 16 字节 ARM 块头及标记值。链表使用区域偏移，便于主机检查。主机覆盖双侧合并、尾部不足、归错池和溢出。两版三套栈实验都通过地址核对。另从 RAM 快照读取全部 12 个块头，对照 FIRE、WOLF、1024、USED 的小端表示，逐字节匹配 |
| PDF 第 5–6 页、图 9–10。Bootloader.cpp、Architecture/ARM/Syscall.cpp | 复位增加 .data 搬移和 .bss 清零。SVC 从直接寄存器取参改为由 r1 读取参数游标，服务返回写回 r0。对齐检查和范围检查限定在当前栈 | [ARM 入口](examples/board/switch.s)、[分派器](examples/board/mod.rs) 用 QEMU 验证。仅支持本项目整数和指针参数，服务 5 仍为字节输出，未移植完整 kvprintf |
| PDF 第 8 页第 IX.D 节。TableBasedEventController 与 SyscallSendEvent | 上一版仅允许改读数函数。新 [Registry](src/events.rs) 支持应用允许的事件绑定、查找和注销。拒绝注销活动实例、非法标识和空闲事件 | 主机验证 1 → 3 时又排入 2 的注销保护。QEMU 验证干湿切换时重新绑定。注销的异常分支仅做主机验证 |
| PDF 第 8 页图 12。SimpleThreadBased/KernelServiceRoutines.hpp | 原 create_from 只在主机调用。新增 [独立 ARM 镜像](examples/lifecycle.rs)，通过 SVC 创建高优先级子线程，校验初始化失败回滚、栈保存、阻塞、唤醒及退出回收 | 一次非法入口后连续六轮返回相同槽号，UART 输出逐字节匹配。常驻 Gateway 仍不需要动态服务。生命周期实验固定 1 KiB 栈及子线程入口 |
| PDF 第 10–11 页。Gateway 的 ThreadDispatcher 和 ThreadControlBlock | 旧实现阻塞时即预填成功长度。当前只在接收完成时写入对应线程的保存帧，能处理接收中断唤醒和发起接收时已有数据两条路径 | 错帧恢复、分段和连续三个请求、单独 1,000 次逐字节响应检查通过。协议仍限原控制器的短选项格式 |
| PDF 第 9 页图 13。EmulationController/Controller.cpp | 旧 Python 只做分开测试。增加 [Rust 控制器](examples/controller.rs) 与 [三板启动器](tools/console.py)，补齐 dry、wet、soil、water、coap、gateway、exit 及关阀确认回传 | 三台模拟板同时运行，检查干湿转发、两次确认、缺水、补水、1 次及 10 次网关请求和退出。原控制器对缺水消息只输出状态，未把它直接送入 32 字节翻译通道 |
| PDF 第 5 页第 VI 节。Architecture/x86 的 GDT、IDT、Context.hpp 与 Syscall.cpp | 旧版本只检查帧结构。补充 [Multiboot 引导与切换](ia32/boot.s) 和 [Rust 服务入口](ia32/kernel.rs)。使用 EAX 传服务号，EDX 传参数地址 | v86 实际输出 A>B>A:42 PASS，覆盖 int 255、两条任务栈、内核栈、寄存器恢复和 iretd。尚未覆盖全部硬件中断、跨特权级切换或将三套 ARM 应用移植至 PC |
| PDF 第 11 页表 VII–IX。CMakeLists.Kernel.Eval.cmake | 新增 stack-exp 特性。Monitor 停用计时器，Gateway 上报四条栈基址。修复测量代码把块头计入用户栈的风险，兼容旧归档 | [启动探针](tools/probes.py) 核对两版共 12 条地址。C++ 求值配置裁掉打印路径，Rust 仍有控制台写接口。报告分开保留两版数据 |

### 结果及判断

【本机实测】单位为字节。运行镜像按 ELF 节划分，静态 RAM 排除栈区。用户栈逐条列出，Gateway 第一项为空闲线程。最后一列为启用栈实验的 Flash，未将该配置用于功能计时。

| 镜像 | 功能版 Flash | 静态 RAM | 内核栈水位 | 用户栈水位 | 栈实验 Flash |
|---|---:|---:|---:|---|---:|
| C++ Monitor | 3265 | 216 | 84 | 320 | 2268 |
| Rust Monitor | 3827 | 72 | 288 | 280 | 3815 |
| C++ Actuator | 3055 | 213 | 84 | 360 | 2136 |
| Rust Actuator | 3147 | 72 | 224 | 184 | 3147 |
| C++ Gateway | 4272 | 268 | 88 | 128、356、356、356 | 3792 |
| Rust Gateway | 6028 | 120 | 368 | 72、256、256、256 | 6076 |
| Rust Gateway，fmt-http | 8344 | 120 | 368 | 72、424、424、424 | 未测 |

【本机实测】控制器联调与独立往返测试分开执行。标准脚本三组各 1,000 次。C++、Rust 默认、Rust fmt-http 的往返中位数为 8.369、7.429、9.327 ms，最大值为 55.494、42.910、35.672 ms。部分测量与本机其他构建、回归进程时间重叠，主机负载未隔离，不能据此排序。记录中的原版与 Rust 均未触发无效帧恢复。

【研究判断】前一轮两个事件内核在 Flash 上占优的观察已不适用于本轮。Monitor 增加 1,183 字节，Actuator 增加 1,219 字节。此次同时改变了启动、分配、参数解析和事件控制，无法从总差值归因到单一构件。Gateway 两个格式化版本间相差 2,316 字节 Flash，每个翻译线程水位相差 168 字节。四个块头共 64 字节另计，Rust Gateway 的静态区、用户栈区和内核栈保留量合计为 120 + 4 × 1040 + 2048 = 6328 字节。与上轮相比静态 RAM 一列未变，实际保留量增加 64 字节。后续需要将布局开销、代码开销和运行水位一起记录。

### 问题记录与剩余边界

- 首次 IA-32 交叉链接遇到运行库引用和 16 位重定位超界。采用 panic abort 的独立入口，改为寄存器压入 32 位地址。最终从 Multiboot 实际启动并返回预期结果。
- 三板功能输出正确后，Windows 阻塞读取可能让 exit 等待超时。已改成有界读取、保留已收字节并显式停止及回收线程。复跑通过。
- 默认及 fmt-http 配置分别通过 20 个集成测试和 1 个预期编译失败测试。主机和四个 ARM 入口的 Clippy 通过。动态调度、压缩属性与三板应用的验证层次见上表。
- [原项目仓库清单](https://github.com/orgs/0xTinkertoy/repositories) 中未找到论文使用的 FreeRTOS 和 Zephyr 应用移植及配置。Fast Model 仓库提供模型工程，本机未找到可运行的对应环境。本轮未重建这两套第三方系统、未在 Fast Models 或实物板复测。表 VI 的[文件统计](results/2026-12-18/lines.csv)继续采用明确的文件范围，作者人工划定的装配行数仍不可等价重算。

---

## 2026-12-17 · 初版记录（历史基线）

**2026-12-17 · ARMv7-M 自动浇水案例已跑通，跨平台与论文全量实验仍有差异。**

本次以作者接受稿 [Tinkertoy: Build Your Own Operating Systems for IoT Devices](https://doi.org/10.1109/TCAD.2022.3198907) 为设计依据，页码按用户提供的 12 页 PDF 顺序。功能以固定版本源码为判据。论文数字、原版重测、Rust 实测、研究推断分开记录。

## 1. 范围与版本

| 参照 | 固定版本及关键位置 | 在本项目中的用途 |
|---|---|---|
| [Kernel-Moisture](https://github.com/0xTinkertoy/Kernel-Moisture/tree/74094b9b6563e9ecf1314f5107fd6a575af22367/Sources) | 74094b9 · Main.cpp、User.cpp、EventDispatcher.hpp | 双阈值、启动任务、SysTick 与处理函数替换 |
| [Kernel-Actuator](https://github.com/0xTinkertoy/Kernel-Actuator/tree/e1cfe22e68e9c7d54e6a49e8f83f5c69641f318d/Sources) | e1cfe22 · EventScheduler.hpp、User.cpp | 协作式执行、确认与缺水处理 |
| [Kernel-Gateway](https://github.com/0xTinkertoy/Kernel-Gateway/tree/9fd3f730039201cdaec994689cd6cc39cce0e3c1/Sources) | 9fd3f73 · ThreadDispatcher.hpp、ThreadControlBlock.hpp、CoAP.hpp | 线程接收队列、协议转换 |
| [EmulationController](https://github.com/0xTinkertoy/EmulationController/tree/f7c94e73fba1a6d77f8d99c85d038907e40dcb7d/Controller) | f7c94e7 · Controller.cpp、Experiments.hpp | 构造请求、判断响应、往返计时 |
| [Scheduler](https://github.com/0xTinkertoy/Scheduler/tree/aeda1941af4f819eed57540ed9b8c55486af6724/Sources) 与 [Execution](https://github.com/0xTinkertoy/Execution/tree/22df9e9ab55ab9e7d325504b614452e038280908/Sources/Execution) | aeda194、22df9e9 | 策略、事件、控制块、服务、执行模型 |
| [MemoryAllocator](https://github.com/0xTinkertoy/MemoryAllocator/tree/c7d9655b248e3480f08ccb0663b1416501647118/Sources/MemoryAllocator) 与 [TinkerLibrary](https://github.com/0xTinkertoy/TinkerLibrary/tree/c849f0b402e4015ecae6e7c0bfa1017c982d87ef/TinkerLibrary) | c7d9655、c849f0b | 对齐器、分配器、位图存储 |
| [Architecture](https://github.com/0xTinkertoy/Architecture/tree/72dc2001db8a540cd04f89c7f0a62dc608892fac) 与 [Runtime](https://github.com/0xTinkertoy/Runtime/tree/1317ef0c04262e49f733f6cdbb097547577c0ac1) | 72dc200、1317ef0 | ARM 上下文、启动对象与调用约定 |

三套内核的六个依赖提交一致。[版本脚本](tools/reference.py) 读取仓库中的 gitlink 并检查一致性。使用 Windows 本机的 xPack QEMU 9.2.4 和 GNU Arm 11.3.1，下载后按照对应 npm 发布元数据验证 SHA-256。本机 WSL 缺少虚拟机平台，未占用远程虚拟机的磁盘，也未调整虚拟化设置。

## 2. 八阶段验收

| 阶段及论文位置 | 实现与已验证行为 | 仍有区别的地方 |
|---|---|---|
| 1 调度器，PDF 第 4 页表 II、图 5–6 | [核心](src/kernel.rs) 使用 Policy、OnCreate 和 Priority。优先级单队列及先进先出进入整板。[多级队列](src/scheduler.rs) 覆盖创建、终止、让出、阻塞、唤醒、杀死、两种改优先级、计时、时间片耗尽 | 多级队列是按优先级分组的轮转实现，未移植每层任意策略及全部处理器排列 |
| 2 任务控制块，PDF 第 7–8 页表 III、图 11 | [Task](src/task.rs) 组合栈、属性和输入输出状态。Chain 顺序初始化，retire 逆序终结。实际 Gateway 用常驻栈，短生命周期线程可回收 | 属性采用普通结构体，未照搬所有 C++ 混入类和压缩字段 |
| 3 分派器与服务，PDF 第 5–7 页第 VI–VIII 节 | [汇编](examples/board/switch.s) 保存与恢复上下文。identify、Mapper、dispatch 分离识别、具体服务与公共步骤。实际 SVC 和中断均经此路径 | r1、r2 传固定参数。控制台接口写字节。IA-32 仅验证帧布局和参数适配，未实现整套 x86 启动与中断环境 |
| 4 分配器，PDF 第 5 页图 7–8 | [账本](src/memory.rs) 提供空隙查找、固定池、位图快池与二叉伙伴。[就地空闲链](src/overlay.rs) 复用空块。三种对齐策略。Gateway 启动以 8 字节对齐分配四个栈 | 空隙查找记录已占区间，未逐项复刻原版块头和六个原语。位图、伙伴、回收路径在主机测试，另做 ARM 对象尺寸测量 |
| 5 驱动，PDF 第 10 页表 IV–V | [板级实现](examples/board/mod.rs) 处理异常 11、15、22。UART1 接收和发送、系统计时器、传感器与水阀状态均通过整板模拟 | 湿度与水量由控制器模拟，未连接实际电路。没有实物实时性结论 |
| 6 线程，PDF 第 8 页图 12、第 10–11 页 | [Workers](src/runtime.rs) 实现三个翻译线程及空闲线程。分段接收、阻塞唤醒和连续三帧均通过。[动态控制器](src/controller.rs) 在主机验证创建失败回滚、阻塞、唤醒、终止和复用 | 动态线程服务未装入常驻 Gateway。未验证任意应用线程在实物板上的切换 |
| 7 三种内核，PDF 第 9–11 页图 13、表 IV–VI | 三个独立 ELF 在 LM3S811EVB 运行。控制器在两块板间转发干湿告警，另向网关注入协议请求，检查 54 字节响应 | Python 提供可重复的测试控制器，未复刻交互控制台和整个家庭网络。协议仅覆盖参考报文子集 |
| 8 对照实验，PDF 第 11 页表 VI–IX | 同一模拟器构建并运行原版与 Rust，获取 Flash、静态 RAM、栈水位和 1,000 次往返。另测 C++ 求值配置及 Rust 格式化变体 | 未按作者人工边界重计装配代码行数，未重跑 FreeRTOS、Zephyr 和 Fast Models，不能声称完整重现论文各表 |

## 3. 复现过程与决策

1. **保留旧原型。** 旧示例用 40 单阈值、显式恢复点、BKPT 退出，无法验证异步异常返回。保留为快速回归。新目标按原版低于 30 和高于 50 的条件切换读数处理函数，30 与 50 均不触发切换。
2. **建立 C++ 基线。** Windows 上用 [cpp.py](experiments/tools/cpp.py) 直接执行原工程的分文件编译、启动对象排序和链接脚本。保留 Cortex-M3、C++20、-Os、节回收和动态分配。功能版定义 KERNEL_SIMPLE_PANIC，保留计时器和打印调用路径。另编译带 RUN_STACK_EXP 的求值版。后者禁用 Monitor 定时器，未用来跑浇水链路。原版编译有 CMSIS volatile、汇编写 APSR 和未覆盖方法返回等警告，未改上游代码。
3. **校正串口协议。** 第一次把启动时的共享栈地址误当成干告警。现先验证 0x4657、设备类型及栈地址，再检查干、湿、关阀确认和缺水消息。控制器使用自定义 C++ 位域布局，版本位在低两位。网关输入用原控制器的 localhost、10086、/moisture 和 4 字节负载。
4. **区分两类超时。** 一次 Rust 快照显示读数已经是 65，计时只走了 2,460/5,000。Monitor 功能测试改用虚拟时钟推进。另一次原版[超时日志](results/2026-12-17/earlier-timeout.log)对应异常号 22、程序计数器 0x1f6、r3 为 0。反汇编落在 PL011 轮询接收寄存器的循环。该快照只证明采样时处于等待，不能单靠它断定额外中断的来源。为防止无限等待，测试控制器只在首字节超时后允许最多三次无效魔数填充并记录。**[归档运行](results/2026-12-17/board.log)没有触发填充。** Gateway 从不走恢复逻辑。早期快照被后续运行覆盖，保留了失败日志与此次手工记录。
5. **校正性能对照。** 初版 Rust UART 未启用 FIFO，往返中位数曾为 9.259 ms。改为两版都使用 FIFO 后重新测量。主机不同批次负载变化明显，不能把轮次差直接归因于 FIFO。Rust 单独保留 fmt-http 编译开关，控制格式化实现，其他解析、调度及响应校验相同。
6. **修正嵌套恢复。** 若正在处理优先级 3 的事件，父任务优先级为 1，新到达的优先级 2 事件不能直接恢复父任务。现将未启动事件与暂停帧分开，结束时在父栈位置构造待执行事件。对应 [shared_stack](tests/components.rs) 检查恢复地址和执行顺序。

## 4. 本机实测

[原始摘要与固件 SHA-256](results/2026-12-17/summary.json) · [每次往返耗时](results/2026-12-17/rtt.csv) · [求值配置](results/2026-12-17/eval_flash_ram.json) · [伙伴分配器](results/2026-12-17/buddy.csv)

### 空间，单位为字节

| 功能版 | Flash | 静态 RAM，不计栈 | 内核栈水位 | 用户栈水位，逐栈 |
|---|---:|---:|---:|---|
| C++ Monitor | 3265 | 216 | 84 | 320 |
| Rust Monitor | 2644 | 72 | 240 | 208 |
| C++ Actuator | 3055 | 213 | 84 | 360 |
| Rust Actuator | 1928 | 72 | 184 | 144 |
| C++ Gateway | 4272 | 268 | 88 | 128、356、356、356 |
| Rust Gateway | 6160 | 120 | 388 | 72、248、248、248 |
| Rust Gateway，fmt-http | 8512 | 120 | 388 | 72、432、432、432 |

按 ELF 带分配标志的节及运行地址求和，不计节间空洞。原版可写中断向量表在 RAM，Rust 向量表在 Flash。原版预留内核栈 1,024，Rust 链接脚本预留 2,048，用户栈均每个 1,024。静态 RAM 不含预留栈、运行时分配块头和其他动态开销。按预留量计算，Rust Gateway 仅这三项即 120 + 2048 + 4096 = 6264 字节。不能用静态 RAM 一列推断整机总用量。

栈水位通过填充 0xA5 后用 QEMU 监控协议导出 SRAM，统计从首次改变处到栈顶的距离。包括启动及测试路径，不等于最坏栈深。可能漏计未写入区域或与填充值相同的字节。原版栈按链接符号、16 字节块头和连续分配推算，两个共享栈另用启动消息核对。逐栈峰值未必同时发生。

【论文图表证据】表 VII 的 Tinkertoy 三组 Flash / RAM 分别为 2308 / 116、2277 / 119、3900 / 268。本机 C++ 求值配置依次为 2268 / 216、2136 / 213、3792 / 268。仅移除原版 RAM 中的 96 字节向量表也无法解释所有偏差。功能版、求值版和论文结果分栏保留。论文表 VIII 的内核栈分别为 84、88、88，用户栈为 208、192、1056。测量口径与当前水位法有差异。

### 网关往返，单位为毫秒

| 版本 | 样本 | 最小 | 最大 | 中位数 | 均值 | 总体标准差 |
|---|---:|---:|---:|---:|---:|---:|
| C++ 功能版 | 1000 | 5.239 | 12.319 | 6.276 | 6.455 | 0.761 |
| Rust 默认 | 1000 | 5.198 | 13.170 | 6.280 | 6.485 | 0.902 |
| Rust fmt-http | 1000 | 5.384 | 37.890 | 6.536 | 6.748 | 1.326 |

[测试代码](experiments/tools/board.py) 排除一次预热，串行发送 32 字节请求，计时至收到并校验全部响应。计时含 Windows 调度、Python、回环 TCP、QEMU 和串口模型。三组顺序执行，CSV 中相同行号是各组内部序号，没有配对含义。论文表 IX 记录原版中位数 0.67 ms，环境不同。一次顺序运行不足以主张性能等价或优势。

### 伙伴分配器与构件测试

[buddy.py](tools/buddy.py) 为 ARM 编译对象尺寸探针。N 表示总层数，最大阶为 N−1。原版以 32 位字存储位图，Rust 位图按字节向上取整。N 为 3、4 时原版位图各 4 字节，Rust 分别为 1、2 字节，但完整对象四者都是 12 字节。N 为 5 至 11 时两版完整对象依次为 12、16、24、40、72、136、264 字节。CSV 最后一列按论文图 8 的对照公式 16N 计算，没有编译 Linux 分配器。

每个 Rust 配置通过 16 项集成测试和 1 项预期编译失败测试。核心测试含固定池、就地链、伙伴拆合、4,000 步分配释放序列、生命周期失败回滚和动态优先级。额外 QEMU 回归包括错误请求后恢复、8 字节分段接收、三个请求连续发送和 50/51/30/29 的边界。无消息检查使用有限等待，精确阈值另由主机断言。Clippy 在主机和三个 ARM 入口通过。

### 表 VI 的代码量核对

【论文图表证据】作者按部署时需要编写的装配代码统计，排除应用代码，三种内核依次为 65、90、122 行。公开仓库没有提供逐行标注。

【本机统计】[文件清单](results/2026-12-17/lines.csv) 按 [lines.py](tools/lines.py) 的规则去空行和整行注释。Rust 三个入口分别 25、25、24 行，另有 364 行共享板级代码和 118 行协议及应用辅助代码。原版三个 Sources 顶层目录的 cpp 与 hpp 文件分别有 619、625、667 行。上述清单可核对哪些功能放在共享文件里，不能把入口行数与原版目录总行数相除来声称降低了开发成本。下一轮需先给共享服务、设备专用装配、驱动和应用划定相同的统计边界。

## 5. 候选研究点与否证条件

以下均为本次复现产生的假设。尚未检索同类工作验证新颖性。

### A. 组合以后，局部节省的内存是否真的可用

【实测】默认 Gateway 相比 fmt-http 少 2352 字节 Flash，每个翻译线程水位少 184 字节，三个线程合计少 552 字节。两种镜像仍为每个线程预留 1024 字节，静态 RAM 也同为 120。伙伴分配器同样出现位图缩小而对象尺寸不变的情况。

【推断】在 8 KiB SRAM 的网关上，构件选择、对象对齐和栈预留共同决定能否增加一个线程。若只根据构件字段或单次水位缩小栈，可能没有可用空间收益，或者低估深路径。

【验证】固定输入和工具链，交叉改变格式化方式、翻译线程数、栈尺寸、嵌套路径和报文长度。分别记录对象大小、链接占用、各栈峰值、首次溢出位置、能稳定支持的并发量与尾延迟。先比较手工调整、链接优化和现有栈分析。若简单调参已经稳定满足预算，单独设计构件选择机制的动机不足。

### B. 事件调度策略与共享栈恢复顺序的组合约束

【实测】创建和结束处理器各自通过类型检查，仍需要明确处理 1 → 3 运行期间到达 2 的恢复次序。该情形是新增压力测试，尚未证明原版默认应用会产生该序列。

【推断】如果调度器只给出下一个任务，执行模型还需区分它是未开始的事件还是已暂停的栈帧。两者混淆时可能执行错误处理函数。可先检验能否把恢复要求写成调度器与栈构件之间的约束。

【验证】先从原版控制流和可到达事件序列确认问题存在，再枚举嵌套、同级重入、队列满及事件合并。比较独立栈、共享栈加运行期检查和装配期限制，记录错误恢复、误拒绝的合法装配、最大栈深和事件延迟。若实际可达序列天然满足后进先出，收缩问题范围。

### C. 串口中断内等待对其他服务的影响

【证据】公开的 PL011 接收函数在缺字节时轮询。一次超时快照停在该循环，尚未确定额外进入中断的原因。Rust 使用分段累积状态，代价是每个接收者需要保存进度。

【验证】在同一模拟器分别发送完整帧、拆分帧和长间隔帧，记录中断停留时间、漏掉的采样周期、确认延迟和状态内存。先试简单的空 FIFO 检查及水位设置。若驱动参数就能消除影响，不将其上升为通用构件问题。

### 离线复跑记录

2026-12-17 再次运行 python tools/reproduce.py --offline。[日志](results/2026-12-17/offline.log)、[第二轮摘要](results/2026-12-17/offline-summary.json)和[第二轮原始数据](results/2026-12-17/offline-rtt.csv)单独保留。七个运行镜像的 SHA-256、节大小与栈水位和上一轮逐项一致。两版浇水测试均未触发无效消息填充。C++、Rust 默认和 Rust fmt-http 的往返中位数分别为 6.666、6.594、7.458 ms。前两组的次序与上一轮相反，不据此判断速度优劣。

## 6. 后续记录规则

每次追加日期、对照提交、编译选项、输入、预期、实际、异常证据、是否改变设计、回归结果和原始数据路径。优先保留失败样本。下一轮最需要补的是跨批次交错计时、实际板卡的中断与栈验证，以及原版装配行数的可复核统计口径。


