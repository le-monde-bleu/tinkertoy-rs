# P21 系统组装层重构与替换验收

输入为 [P20 f1be1470](https://github.com/le-monde-bleu/tinkertoy-rs/tree/f1be14709116444ac8f24f76ce633310a8a3ddab)。P21 是本次后续实验的编号。产品改动限于 systems。未改 Cargo 特性、应用业务、模块库、composition 或可信底座。无新堆分配、unsafe 或第三方依赖。

## 设计和使用

原版 Kernel-Gateway/Sources/ThreadScheduler.hpp 用 Scheduler::Assembler 选择 FIFO::LinkedListImp 和创建、阻塞、唤醒处理器。ThreadDispatcher.hpp 另有 kTranslators 链表，Main.cpp 部署调度器、控制器和 FreeListAllocator。Kernel-Moisture 和 Kernel-Actuator 的 EventScheduler.hpp 分别选择优先级抢占和协作 FIFO。参考本地冻结 C++ 源码，[作者仓库](https://github.com/0xTinkertoy)。这里沿用按职责定义、在系统入口安装的方式；保留 Rust 静态栈和有界池，不引入未使用的通用堆。

|配方|开发者选择位置|本轮替换及必须保留的语义|
|---|---|---|
|Monitor、Actuator|[monitor.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/monitor.rs)、[actuator.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/actuator.rs) 的 Handlers、Dispatch 和表项|各换成稀疏注册表。保留 Monitor 动态重绑、抢占和 Actuator 协作返回。事件不是可运行的线程，不另加线程调度器|
|Gateway|[threads.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/threads.rs) 定义就绪存储、等待存储、策略、事件与调度器，[gateway.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs) 选择缓冲区、映射及启动|就绪队列、等待队列、整个调度器分别单换。槽 0 空闲，三个永久读者，协作单优先级。接收顺序仍需 FIFO|
|Pipeline|[pipeline.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/pipeline.rs) 选择 Jobs、stage、Startup::State 与任务入口|换成两项环形队列。[transfer.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/transfer.rs) 提供默认队列和双任务交接。替换队列无需重写服务|
|Lifecycle|[lifecycle.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/lifecycle.rs) 的 ReadyQueue 与 select|数组替换链表。选择函数只提出候选，Workers 仍校验成员身份和保存结束回执|
|Sampler|[main.rs](../../systems/sampler/src/main.rs) 选择 Port、Mode、Pipe 和 Startup::State|Direct → Split，Auto 随提供者保留独立归还记录。[session.rs](../../systems/sampler/src/session.rs) 承担任务交接。新 Policy 必须遵守请求与停写服务协议|
|Thermal|[thermal.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/thermal.rs) 选择注册表、容量与入口|稀疏注册表。[alarm.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/alarm.rs) 的 Nested 保留两层同步抢占，确认和取回仍按序号配对|
|Edge|[edge.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/edge.rs) 独立选择告警接线、Jobs、校准、Port 与 Mode|Auto → All。继续走采样、取消、拒收重试和风扇反馈，最后两槽空闲。改动不影响 Thermal|

例如只替换 Gateway 的接收等待队列，在 threads.rs 引入实现后将 `type WaitQueue = Fifo<SLOTS>;` 改为 `type WaitQueue = Array<SLOTS>;`。无需改控制器、就绪队列、应用或底座。独立的 [数组队列](array.rs) 和 [整调度器](schedule.rs) 均为实验提供者。整体替换还要选择对应构造函数。通过 Controller::new 可直接传入不实现 Default 的状态。保留原有 ReaderSet 和 Readers 名称供原使用者调用。

调度器必须提供 Schedule<SLOTS,1,false> 和 Create、Block、Wake 三种 Handle。等待队列需要 Fits<SLOTS,1>。这些约束检查尺寸声明与操作存在性。FIFO、准确删除、拒绝时不改变状态仍由提供者履约。控制器在读字节前排除越界、空闲和非阻塞候选。取到有效队首后连续读到帧满或输入暂空，避免每字节重复查队首。保留分片进度，恰满 32 B 才发布、移除、唤醒。错误队首导致本次停止读取，可能持续背压。没有证明两个同时谎报状态的实现安全。

没有为每个字段发明新 trait。Pipeline 的 Endpoint 和 ClosedSession 仍一起维持单请求和拒收重试，未开放任意替换。Sampler 和 Pipeline 可替换整个 Policy，未将每个状态转移做成独立策略。告警控制需要同步嵌套，直接改为协作排队会违反该协议。替换实验只覆盖表中的配置。

## 工作量、代码规模与复杂度

[计数程序](audit.py) 与 [逐配方统计](results/summary.json)。物理行剔除空行与整行注释。入口只数二进制根文件。系统侧总量包括相应的协议、适配、测试负载断言和共享实现，按应用完整计入，最后一行对文件去重。浇水 lib.rs 按 Input 和 Controller 分区，公共头保守计入。mixed/lib.rs 整体计入 Pipeline、Edge。两种 Gateway 条件路径合并数一次。未计 apps、通用库、测试文件及实验驱动。这是同一组配方的维护量代理，不能等同人工工时或论文表 VI 的逐类统计。

|配方|入口行 P20 → P21|含共享实现行 P20 → P21|
|---|---:|---:|
|Monitor|95 → 96|161 → 164|
|Actuator|95 → 96|161 → 164|
|Gateway|141 → 141|248 → 273|
|Pipeline|73 → 47|139 → 146|
|Lifecycle|86 → 90|86 → 90|
|Sampler|143 → 103|143 → 149|
|Thermal|12 → 17|94 → 100|
|Edge|76 → 85|224 → 234|
|合计|721 → 675|1033 → 1092（去重）|

入口少 46 行主要来自拆出交接策略。完整系统层多 59 行（5.7%），再排除 use 起始行与纯分隔符行后 780 → 822。类型别名及关联类型声明 14 → 29，函数 85 → 89，控制关键词 76 → 77（if、while、match、loop、行首 for，非圈复杂度）。增加的工作集中在显式绑定和接口边界。不能声称首次组装总代码减少。独立替换改变的是需要接触的文件和职责。

## 资源及行为

[基线](results/before.json) 与 [重建结果](results/after.json) 使用同一绝对路径，基线 target 移开后从空缓存构建当前版，避免保留时间戳导致误用旧镜像。两端各八个主配方和一个逐字 Gateway。单位 B，ARM 为加载文件量（此处等于 Flash），IA-32 为 PT_LOAD 文件量。预留栈段和 .bss 均无变化，ARM .data 为零。未将 IA-32 文件量解释为 RAM。

|配方|ARM P20 → P21|IA-32 P20 → P21|ARM .bss / 栈段|
|---|---:|---:|---:|
|Monitor|2194 → 2194|3869 → 3869|80 / 1040|
|Actuator|2074 → 2074|3945 → 3945|64 / 1040|
|Gateway 批量|4220 → 4460|6388 → 6502|280 / 4160|
|Gateway 逐字|3884 → 3888|6100 → 5918|232 / 4160|
|Pipeline|3469 → 3469|5225 → 5225|16 / 2080|
|Lifecycle|6276 → 6276|9635 → 9635|128 / 2080|
|Sampler|9552 → 9552|13499 → 13499|40 / 3104|
|Thermal|3845 → 3845|5497 → 5497|56 / 2064|
|Edge|12328 → 12328|17622 → 17622|72 / 2064|

七个非 Gateway 配方的 ARM 加载字节一致。IA-32 即使尺寸相同也有内容差异。批量 Gateway 两端增加 240 / 114 B。IA 内存量 41604 → 41710 B。针对变化的主路径重测 [ARM 执行栈](results/gateway-sp.json)，内核 144 B，任务 96/272/272/272 B，联合峰值 1032 B，与 P19 一致。未重测逐字路径栈、IA 活动栈、RTT 或指令分布。

第一版逐字节断言队首状态时 ARM 4552 B。改用默认处理器或直接调用 Multi 仍为 4552 B（[接线对照](results/probe.json)）。[队首检查对照](results/guard.json) 中逐字节拒绝为 4444 B，按分片拒绝为 4460 B。选择后者，多 16 B 换取每片只查一次队首，不声称实测提速。[内联提示](results/placement.json) 未继续减小镜像。剩余差额包含泛型代码生成和合法性检查，未分离为单个原因。

[20 次替换回执](results/swaps.json) 均与默认业务结果一致。替换实现的开销应单列。例如数组就绪队列令批量 Gateway ARM .bss 从 280 降至 248 B，但 ARM 文件量升至 5332 B，IA 文件量升至 12126 B。该样例包含数组搬移、边界及失败处理，未单独归因每条指令。它用于证明可替换性，不作为默认优化。逐字版无专用池，批量版池 108 B，Sampler 与 Edge 默认 PIPE 16 B，切换 Split 或 All 后为 20 B。其余配方未发现对应存储。符号检查不能证明所有内联代码均消失。

## 重放

沿用 [P20 环境](../p20/README.md)。从仓库根目录执行。历史 P20 审计会检查工作树与旧提交一致，复验旧版本时应在对应提交执行。

```powershell
python -B experiments/p21/run.py
python -B experiments/p21/audit.py
```

第一行重建并执行，第二行可单独离线复核。可选 `python -B experiments/p21/run.py probes` 只复做尺寸归因。工具在临时目录导出冻结输入，覆盖三个系统包，变体仅改临时副本的选择代码。正式产品不需要 Python。工具依赖目录长度和既有模拟器，重复研究应保持相同环境。

[宿主](results/host.txt) 20 项、[定向 Miri](results/miri.txt) 9 项通过，含错误队首不读取、分片、发布与复用。Miri 仅覆盖宿主。三种 Gateway 替换各自还重跑浇水测试。[等待容量不足](results/capacity.txt) 与 [缺 Wake](results/wake.txt) 在编译阶段按预期拒绝。保留 P20 未改变的底座、模型、契约选择器等既有证据，未重复全量历史矩阵。
