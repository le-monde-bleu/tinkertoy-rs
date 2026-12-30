# 论文表 VI 与 P10.15 的组装工作量复核

[论文](https://doi.org/10.1109/TCAD.2022.3198907) 第 XI 节 C 小节以每台设备构造内核的 SLOC 衡量投入，明确排除应用代码。表 V 要求分配服务号、实现映射及中断处理等。表 VI 将构造分为 ASM（用积木组装）、WFS（手写）、MIX（混合），三种都计入。正文说 Actuator 与 Monitor 共享约八成代码，却分别报告 90 和 65 行。因此每台独立交付完整计入所需的系统侧共享实现。

作者未在表中给出逐行清单、括号与日志规则，无法由公开源码唯一还原原计数。例如 Monitor 的 EventControlBlock.hpp 第 19–27 行包含能力组合和地址顺序比较，表 VI 的 TCB 仅 1 行。EventDispatcher.hpp 第 47–92 行同时包含 SysTick 和 UART，表 V 强调的是定时器。以下为两边独立重计，不把本地结果冒充论文原值。

## 计数规则

- 用未加 UART 和 idle 实验补丁的作者 C++ 目录及 P10.15 Rust 源码。按内核职责逐行分配，每行只计一次。计入类型和存储选择、注册、服务号、节点专用服务、陷入分派、中断、任务初始化和启动配置。已有通用模块、底座实现及宏展开产物不计。
- 排除应用处理函数、客户端调用封装、双方协议定义、通用板级驱动、启动汇编、切换器和现场构造器内部实现。选择或调用这些实现的节点代码保留。排除打印服务及对应 ID、栈实验专用分支。C++ Main.cpp 的板级初始化调用与辅助函数保留，另做去除辅助函数的检查。
- 主口径按有实质内容的源行计数。统一去除空行、注释、纯分隔符行、导入、头文件保护、纯诊断及其续行。保留断言内实际执行的初始化、运行检查、类型别名和有语义的属性。此规则仍受换行及一行多个枚举项影响，不是语句数或工时。
- Mapper 一栏扩展到服务号、服务选择和相关节点例程。Rust 的匹配臂往往同时实现三者。Dispatcher 计陷入分流与动作转换。TCB 指独立任务状态，Controller 含节点控制状态。多职责声明按主要职责归一次，逐类差异不能单独作为模块优劣的证据。

## 共享代码边界

|文件与行号|处理|依据|
|---|---|---|
|[event_port.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/event_port.rs) 1–14|不计|导入、客户端 Port、调用、发包与结束封装。对称排除 C++ Syscall.cpp 和应用入口|
|同文件 15–21、23–42|两事件节点各计 19 行|将事件结果映射成机器动作，选择单栈、UART、深度、握手和空闲入口，依赖具体 Driver 与节点常量|
|[Input](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 11–32|两事件节点各计 14 行|保存分片位置并拼接 8 B 帧，直接调用本协议 decode。纳入中断接收。C++ 选用现成 PL011 接收原语，只计调用和节点处理|
|[Readers](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 33–104|仅 Gateway 计 46 行|包括读者数与 Run 别名、等待队列、私有帧、启动、阻塞、取字、唤醒。类比 ThreadControlBlock、ThreadController 和 ThreadDispatcher 的接收路径。它只服务 Gateway|
|[Gate](../../apps/actuator/src/lib.rs) 12–18|仅 Actuator 计 5 行|服务端持有阀门状态并执行 set，对应原版 kOpenGateRoutine 和 kCloseGateRoutine。应用层 open、close、alert 不计|
|[三个节点](https://github.com/le-monde-bleu/tinkertoy-rs/tree/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src) 的 handlers!、worker、端口实现|客户端入口不计，内核注册计|C++ User.cpp 同样排除，User.hpp 内核注册使用的事件号保留。Rust 的事件号通过注册顺序与匹配表达|

## 八项逐项比较

每格依次为 **论文原值 / 本地 C++ / P10.15**。只对后两项计算比例。

|职责|Monitor|Actuator|Gateway|源码差异|
|---|---:|---:|---:|---|
|Scheduler|8 / 13 / 1|8 / 14 / 1|8 / 15 / 4|C++ 的 SchedulerTraits、Assembler、idle 查询单独声明。Rust 在 Events 或 Run 类型处选择|
|TCB|1 / 9 / 0|1 / 7 / 0|29 / 28 / 12|两个 Events 声明已计入 Scheduler，不重复计独立 TCB 行。Gateway 按槽保存帧及进度|
|Controller|1 / 6 / 1|1 / 6 / 2|14 / 16 / 13|C++ 另有事件映射和表控制器。Rust 的注册表与状态控制部分已随 Events 选定|
|Mapper 与节点例程|21 / 49 / 12|23 / 59 / 19|17 / 30 / 27|原版逐项路由和服务函数，Rust 用 service_ids!、match 或服务表。通用发送在底座，Gateway 另需 WORD|
|Dispatcher|2 / 2 / 10|2 / 2 / 12|1 / 1 / 11|C++ 直接选定 Dispatcher 特化，Rust 的 Policy 还显式处理来源、返回动作和拒绝路径|
|ISR|12 / 16 / 27|36 / 19 / 26|29 / 14 / 11|事件端 Rust 自行保存分片进度。Gateway 两边都维护等待和完成状态|
|Init Tasks|7 / 15 / 7|7 / 15 / 6|13 / 12 / 8|Rust 静态注册及永久槽初始化，原版显式注册或分配栈并执行初始化器|
|Startup|13 / 26 / 18|12 / 22 / 18|11 / 20 / 12|原版节点 Main.cpp 额外承担部分硬件配置，Rust 复用底座|
|合计|65 / 136 / 76|90 / 144 / 84|122 / 136 / 98|独立交付分别少 44.1%、41.7%、27.9%|

三个独立节点求和为 416 → 258 行，少 38.0%。不能把三项相加解释成一次性开发成本。两事件节点同时交付时，Rust 的 33 行共享内核逻辑只需维护一份。未对 C++ 复制或近似相同的逻辑进行语义去重。

## 敏感性与结论

|规则（C++ / Rust）|Monitor|Actuator|Gateway|
|---|---:|---:|---:|
|选定范围的非空物理行，含括号和日志|215 / 107|225 / 116|231 / 134|
|再去除诊断，保留括号与局部导入|195 / 107|209 / 116|208 / 133|
|主口径|136 / 76|144 / 84|136 / 98|
|主口径再去掉原版板级初始化辅助函数|124 / 76|135 / 84|127 / 98|

上一轮的 107 / 109 / 134 是物理行。此次补入 Gate 的 7 个物理行后为 107 / 116 / 134。简化后的差距仍与框架和系统之间如何分工有关。原版直接暴露更多专用状态、服务及硬件初始化，Rust 将部分职责放进通用实现。C++ 的模板也能封装同类逻辑。数据仅支持这三套本地配方在上述规则下源码更少，不能证明比作者公布的工作量更低、Rust 自动节省同等比例，或新开发者所需工时更少。

## 复核

仓库根目录运行 `python -B experiments/p1015/table_vi.py`，可在命令末尾指定含 Kernel-Moisture、Kernel-Actuator、Kernel-Gateway 的 ref 目录。仅依赖 Python 标准库。[脚本](table_vi.py) 用历史摘要校验 C++ 文件，检查切片不重叠和 Rust 物理行数。[逐行清单](results/table-vi.json) 保存输入 SHA-256、范围、主口径行号和各规则结果。S/T/C/M/D/I/A/B 顺序对应表中八行，H 是启动中的硬件辅助函数子集。分类属人工判断，复算只检查执行规则。
