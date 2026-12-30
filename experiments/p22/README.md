# P22 独立系统组装工程

对照 [P21 整理后提交](https://github.com/le-monde-bleu/tinkertoy-rs/tree/85fa0f2ddc40becaf8ee5945a754085703c2854b)。目标是只选择需要的依赖并让每个系统能单独构建。应用业务代码、底座、通用构件和 composition 均保持原样。

## 入口与依赖

八个系统各有自己的 Cargo.toml 和 src/main.rs。选择入口见[首页](../../README.md)。各工程可通过 Cargo 单独选择，仍共享工作区版本、发布配置和链接脚本。每个二进制只有一处 install!。系统入口通过类型别名、服务表和 Startup 选择构件，不增加运行时组装层。

- [Gateway](../../systems/gateway/src/main.rs) 的文件开头列出接收方式、服务路由、栈和启动任务。线程配方单列于[同包库](../../systems/gateway/src/lib.rs)，宿主测试可直接实例化相同的调度器、就绪队列和等待队列，无需模拟机器启动。修改 ReadyQueue 不会同时修改 WaitQueue。控制器只约束能力和容量。
- Monitor 和 Actuator 共用 [wire](../../systems/shared/wire/src/lib.rs) 的帧接收及 [event_port](../../systems/shared/event_port.rs) 的机器适配。Thermal 和 Edge 共用 [alarm](../../systems/shared/alarm.rs)。这两个适配文件需要配方的类型或回调，由 main.rs 显式引入，在调用工程的 forbid(unsafe_code) 下编译，避免引入新的转发 trait。复制工程时须带上实际引用的共享文件。
- [stages](../../systems/shared/stages/src/lib.rs) 从 Mixed 的库目标中提取，供 Pipeline、Edge 和 Mixed 使用。Mixed 的日志任务及其启动配置未引入 Pipeline 和 Edge。Edge 仍然组合三份业务库，采样、温度判断和风扇控制分别来自 Sampler、Thermal 和 Edge。其余七个工程各只接入自己的应用库。
- [依赖图](results/dependencies.json) 记录直接包依赖。[独立构建](results/isolated.json) 每次创建仅含选定工程、传递依赖和所需共享源码的离线工作区，重新生成锁文件并构建 ARM release。八个工程均通过，无其他系统工程。未宣称仅复制 main.rs 就能构建。

## 组装工作量与复杂度

沿用 [P21 口径](../p21/audit.py)，排除空行和整行注释。入口计各二进制根文件，完整口径计入控制器、协议、会话及共享适配。同一文件在总量中只计一次。清单另计八个系统及涉及的共享库、Mixed，不含工作区根清单、锁文件、测试和实验工具。代码量只作为维护工作量代理，未测开发时间。

|指标|P21|P22|
|---|---:|---:|
|八应用所在系统包数|3|8|
|入口合计|675|677|
|系统侧 Rust 去重|1092|1093|
|排除导入和纯标点后|822|827|
|控制流关键词|77|77|
|类型别名 / 函数|29 / 89|29 / 89|
|配套 Cargo 清单非空非注释行|113|187|

[逐项统计](results/summary.json)。两处告警路径声明增加两个入口行。拆分后不再把 Gateway 的调度导入计入事件配方。多出的维护量集中于显式包清单，未减少总代码量。未使用生成器或引入统一系统构造器。

## 资源开销

[重建前](results/before.json) 和 [重建后](results/paired.json) 在同一绝对路径、空 target、相同 release 参数下构建。下表为 PT_LOAD 文件字节和内存字节变化。ARM 另核对可装载非 NOBITS 节总量。IA-32 的文件量不是 Flash。Gateway 默认不开 batch，表中两条分列。

|应用|ARM 文件 B|IA-32 文件 B|IA-32 内存变化 B|
|---|---:|---:|---:|
|Monitor|2194 → 2194|3853 → 3865|+4|
|Actuator|2074 → 2074|3929 → 3941|+12|
|Gateway 逐字|3888 → 3892|5906 → 5910|−4|
|Gateway 批量|4460 → 4460|6486 → 6482|+4|
|Sampler|9552 → 9552|13491 → 13491|0|
|Pipeline|3469 → 3469|5221 → 5213|0|
|Lifecycle|6276 → 6276|9611 → 9603|−16|
|Thermal|3845 → 3845|5485 → 5497|+4|
|Edge|12328 → 12328|17598 → 17610|+12|

两端 .bss、栈预留和池符号容量不变。ARM 唯一增量为逐字 Gateway 的 .text 多 4 B，未进一步归因到指令。IA-32 .text 不变，文件变化集中在 .rodata，内存量还受装载段对齐影响。不同路径下即使未修改的 Sampler 也会出现尺寸差异，因此只用同路径数据比较，另存的运行记录用于功能对照。没有重测活动栈或执行时延。

## 验证与复现

[72 项宿主测试](results/host.json)、[18 次默认及批量运行](results/after.json)、[20 次替换](results/swaps.json) 和 [两项编译拒绝](results/rejected.json) 通过。ARM 使用 QEMU，IA-32 使用 v86。重放 P21 的 UART、输出与事件顺序，检查装载段、静态池和堆分配符号。替换包括三套稀疏注册表、三种 Gateway 选择、Pipeline 环队列、Lifecycle 数组队列、Sampler Split 和 Edge Full。构件替换只改临时副本。编译拒绝针对等待队列容量不足与缺失 Wake 路由。符号检查和运行用例不能证明所有路径均已裁剪或任意实现都满足协议。

在仓库根目录运行。离线复核只需 Python、Git 和基线提交。重建沿用 [P21](../p21/README.md) 的工具链、两个目标、Node、共享模拟器及 pyelftools。完整运行会刷新本阶段记录，临时工程由脚本回收。指定 paired、isolated、default、swaps 可独立执行对应步骤。

```sh
python -B experiments/p22/audit.py
python -B experiments/p22/run.py
```

旧脚本若要求原来的工程名、旧目录或源码指纹，使用对应冻结提交。P22 更新了 machine.mjs、p9/check.mjs、p19/work.mjs 的当前构建入口。P21 的原始结果未重写。本轮未重跑 Miri。
