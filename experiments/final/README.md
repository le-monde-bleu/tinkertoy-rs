# 第一阶段最终验收 · P10.16

冻结 [d80a3031](https://github.com/le-monde-bleu/tinkertoy-rs/commit/d80a3031f2699240b89328933f01878217915f26)，本地注释标签 `phase1-p10.16`。后续 P11 起以此为对照。验收工具与记录在冻结提交之后单独维护。没有改变运行时代码。

**结论。** 三节点在所测输入下与本地 C++ 可运行版业务输出一致，ARM Flash、非栈静态 RAM、各栈独立峰值之和均较小。预留预算更大，Gateway 的指令开销更高。与论文相比 Monitor 活动栈仍偏大。第一阶段按功能与可组合性验收通过，不主张全面优于原版。

## 比较对象和口径

- 对照 [TCAD 论文](https://doi.org/10.1109/TCAD.2022.3198907) 图 8、表 VI–IX（作者版 PDF 第 11 页）及[固定版本源码](../../docs/type-safe-composition/P1-P20.md)。作者 C++ 的原样构建只做静态比较。动态实验使用独立副本中的 [UART 和 Actuator 空闲现场修正](../tools/cpp.py)。[六份 C++ 重建](results/cpp-build.json)均与历史 ELF 摘要相符，运行时由测试驱动读取等哈希的归档镜像。未将运行修正归于作者。
- Rust 1.82.0、Cargo frozen、关闭增量，git archive 导出至空目录。[输入摘要](results/inputs.json)绑定版本。`p9` 是测试脚本的 Rust 标签，`pinned` 为历史 N30 参照。ARM 三个 ELF 与 P10.16 一致。共用已安装工具链、模拟器和固定源码依赖，没有复用 Rust 构建目录。
- ARM Cortex-M3 用 QEMU 9.2.4、LM3S811EVB；[三节点闭环](../compare/loop.py)另用 LM3S6965EVB。C++ 用 ARM GCC 11.3.1。论文的 GCC 10.2.1、50 MHz Fast Models 和最终链接输入没有复现。IA-32 用 v86 核对 Rust，不把作者通用 x86 移植视作有可比较的 IA-32 浇水系统。FreeRTOS、Zephyr 见[历史补测](../compare/README.md)，未混入此次重测。

## 功能与可组合性

沿用[十类逻辑职责对照](../phase1/README.md)和[构件清单](../../docs/type-safe-composition/coverage.csv)，本轮以实际构造、正反例和最终产物验证替换边界。

|职责|原版与本轮验证|
|---|---|
|Constraints、TCB、Controller|C++ 接口要求对应 Rust 能力约束和常量检查。[任务记录](results/p4.txt)在两端最小 4 B、带属性 16 B、紧凑 12 B。紧凑后四槽控制器仍为 64 B。检查缺失优先级、永久任务回收、[容量、栈及配套入口](results/p96.txt)。|
|Scheduler|原版 Gateway [ThreadScheduler](https://github.com/0xTinkertoy/Kernel-Gateway/blob/9fd3f730039201cdaec994689cd6cc39cce0e3c1/Sources/ThreadScheduler.hpp) 链表换四槽数组，Rust Fifo 换 Linked，保留 FIFO 语义。ARM [替换](results/swap.json)维持 9 个响应，缺 next 和错误 Ready 各拒绝一次。C++ Flash/静态 RAM 增 28/12 B，Rust 增 160/0 B。替换方向相反，仅说明可替换性。|
|Memory Allocator|[两端对象与凭证负例](results/p6.txt)及 [Buddy](results/buddy.json) 对照。16 B 基本块，L=3…12，C++ MaxOrder=L−1，Rust 叶数 2^(L−1)。L=3、4 时位图 4/4 对 1/2 B，对齐后完整对象仍均为 12 B。十档对象均等大。图 8 的 16L 是论文估算，未运行 Linux。|
|Context Switcher、Execution State|两端启动与寄存器返回 [4 项](results/p2-machine.json)。异常帧与切换原语按平台配套，底座内部不能任意交叉。|
|Dispatcher、Kernel Service Routines|C++ Mapper/例程与 Rust 类型键、映射和注入对照。[服务与时钟](results/p7-machine.json)两端 4 项，[外部服务](results/p7.txt)核验重复号、保留号、缺少服务与唤醒能力。|
|Execution Models|[两端 4 项](results/p8-machine.json)覆盖事件嵌套、处理器替换、静态线程。[栈预算](results/budget.txt)验证 ARM 事件和线程栈区 2064/5136 B。|

[主机](results/host.txt)与 [Miri](results/miri.txt) 同一组 49 项各通过一次。仓库外构造 [6 种节点](results/field.json) 和 [4 种路由](results/routes.json)，两端共 20 项。另做[交叉替换](results/probe.json)，直接分派配新接收器、类型路由配旧接收器，两端两事件节点共 8 项。独立标记构建中事件节点只有 route/frame，Gateway 只有 table。缺 TryFrom 及空帧拒编。标记不参与正式测量。

[9 组串口记录](results/p9.json)覆盖两平台 Rust 及 ARM C++，每实现 Monitor、Actuator、Gateway 分别回传 40、88、486 B。事件节点只归一化首帧栈地址字段，Rust 按 [ELF 符号](results/symbols.json)核验。三轮闭环每侧 62 条记录，除两处地址外顺序及字节一致，见 [C++](results/loop-cpp.json) 与 [Rust](results/loop-rust.json)。这是指定负载下的可观察等价，未证明所有时序等价。

## 表 VI 与代码规模

按[逐行边界](../p1015/TABLE-VI.md)独立交付计入系统侧共享实现，排除应用业务及客户端，保留 Gate。 [八类分项](results/assembly.json)按论文顺序。论文没有公开逐行清单。

|节点|论文 SLOC|本地 C++ 实质行|Rust 实质行|Rust 非空非注释物理行|
|---|---:|---:|---:|---:|
|Monitor|65|136|64|89|
|Actuator|90|144|69|95|
|Gateway|122|136|98|134|

Rust 实质行合计 231，去重 212。事件节点复用 Routed 和 FrameReceiver，Gateway 仍自管请求及等待队列。与本地 C++ 的 416 行相比少 44.5%，不能推导开发工时。对论文原值，采用物理行口径时三个节点均更高，不能宣称直接复现论文计数。

[生产源码](results/report.json)按文件去空行、注释、测试和外部依赖，含汇编。C++ 公共层 10791 行、节点 2301 行，Rust 公共层 3143、接线 417、应用 136 行，共 3696 行。差异包含目标范围、C++ 运行时支持、节点重复代码、Rust core 外置等因素。按 [Rust 词法指标](../p1016/results/recipe.json)，核心加接线共 333 个函数、180 个分支、25 个循环、98 个短路操作，unsafe 命中 43 行。未跨语言比较词法复杂度。

## 表 VII–VIII · 字节

ARM 统计有内容的分配节及不含栈的静态 RAM。表中每格为 Flash / RAM。活动栈以 [SP 轨迹回放](verify.py)划分内核和任务，独立栈峰值之和允许发生在不同时间。

|节点|论文|本地原样|本地修正|Rust|Rust 较修正版 Flash / RAM|
|---|---:|---:|---:|---:|---:|
|Monitor|2308/116|3269/216|3265/228|2194/80|−1071/−148|
|Actuator|2277/119|3056/213|3056/225|2074/64|−982/−161|
|Gateway|3900/268|4272/268|4264/268|3896/232|−368/−36|

|节点|论文内核+任务|本地修正|Rust|联合峰值 C++ → Rust|静态 RAM 加栈预算 C++ → Rust|
|---|---:|---:|---:|---:|---:|
|Monitor|84+208=292|84+320=404|56+304=360|404 → 336|2292 → 3168|
|Actuator|88+192=280|84+216=300|64+176=240|300 → 240|2289 → 3152|
|Gateway|88+1056=1144|84+1208=1292|136+888=1024|1012 → 1000|5452 → 6440|

- 本地原样 C++ Flash 已比论文高 961/779/372 B。运行修正仅改变 −4/0/−8 B。编译器与链接差异尚未单独归因。Rust 静态任务与按需接线减少部分管理代码，但不能把差额全归于语言。
- Monitor 相对论文任务峰值多 96 B、内核少 28 B，合计多 68 B。本地 C++ 任务峰值也比论文多 112 B，缺少原始轨迹，不能定位论文与复测间的全部调用帧差异。Gateway 独立峰值之和减少 268 B，同刻仅减少 12 B。任务栈错峰影响结论。
- 两端 ARM 配置每任务 1024 B 加 16 B 头或间隔，分别有 1、1、4 个任务。Rust 内核栈预留 2048 B，C++ 为 1024 B，抵消静态 RAM 节省。预算不含链接空洞、其他池及动态分配。
- [IA-32](results/ia32.json) 按 PT_LOAD 文件量/BSS 分别为 3853/22720、3929/22704、5988/35156 B，不能与 ARM 直接相加。基准绝对路径长 33 B，增加 8 B 后三个镜像均多 24 B、BSS 不变，各含三处路径。按等长路径比较，不要求不同根目录下 ELF 哈希一致。

## 表 IX · Gateway

[主机 RTT](results/rtt.json)与[客体指令](results/guest.json)独立测试。32 B CoAP → 54 B HTTP，逐字节核对。每实现每种测量 10 组，每组预热 10 次再采 100 次，交替先后，共 4000 个正式样本。

|指标|本地修正 C++|Rust|
|---|---:|---:|
|RTT 中位 / 均值 / P95，ms|4.773 / 4.975 / 6.897|4.800 / 5.153 / 7.180|
|首读至末写指令中位数|3143|4081|
|末读至末写指令中位数|2620|3143|
|末读至首写 / 发送指令中位数|2195 / 424|2545 / 597|

论文中位 0.67 ms、均值 0.66 ms。本地含 TCP、主机调度与 QEMU 等待，两侧各赢五组中位数。末读至末写 Rust 多 523 条（20.0%），其中转发准备多 350、发送多 173。C++ 直接传递缓冲地址，[Rust](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs)核对调用者、分八个字取回数据并分块发送。独立分片轨迹中 SVC 为 91 → 103，UART 中断 20 → 18。支持传输路径有差异，未隔离每项检查的因果成本。首读至末写还包含串口等待，不代表周期数。

## 可信边界与复现

[展开及 LCS](results/lcs-after.json)各目标 15 个上层目标均无命中，可信 crate 闭包只含 tt-startup。按 Monitor、Actuator、Gateway 顺序，ARM 底座/总 LCS 为 58/138、61/144、71/177，IA-32 为 56/135、59/141、70/179。按[带位置 LLVM IR 行去重](../p1011/README.md)，不含独立汇编和工具链。该审计构建单独使用调试信息，不参与资源表。Miri 不执行裸机汇编，以上不构成完整的 TCB 健全性证明。

在冻结源码及本目录工具共存的工作树根运行。沿用[工具目录](../phase1/README.md)，另需 nightly-2025-02-01 Miri 和 P9.5、P10.15 的 Git 历史。输出使用全新目录。首次按阶段执行，以下入口按相同阶段串行复跑。第二条仅离线核验，第三条复核组装逐行清单。

```powershell
python -B experiments/final/run_all.py "$HOME/phase1-final-repeat"
python -B experiments/final/verify.py
python -B experiments/p1016/report.py
```

工具在临时副本中调整旧驱动的输入选择、路径长度和可选依赖预期，保留旧结果。若路径长度或工具链不同，先核对测量环境。原始摘要、时序样本、压缩轨迹和负例记录保留在 [results](results/)。
