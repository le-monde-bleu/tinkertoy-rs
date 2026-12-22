# P6 构件组合实验与复测

[实验配置](../../systems/matrix/profiles.toml) · [应用驱动](../../systems/matrix/main.rs) · [事件组装](../../systems/matrix/events.rs) · [线程组装](../../systems/matrix/threads.rs) · [资源数据](../../results/architecture-p6/matrix/resources.csv) · [逐服务记录](../../results/architecture-p6/matrix/services.csv)

## 工作负载与可比范围

在 QEMU 的 LM3S811EVB 上固定 64 KiB Flash、8 KiB SRAM、Cortex-M3 和同一 Rust release 配置。使用 [Monitor](../../applications/monitor/src/lib.rs) 的 sample、notify 和 [tt-api](../../api/src/lib.rs) 的 Sensor、Output。板内输入序列为 30、29、29、50、51、51、20、65，循环四次。初始等待干燥，低于 30 才发干燥告警，高于 50 才发潮湿告警。相等、重复或尚未跨过另一侧阈值的读数不应触发重复告警。

每轮预期干、湿、干、湿四个协议帧，共 32 次采样、16 次通知。驱动在一次采样及其产生的通知全部完成后才发起下一次采样。主机校验 128 字节业务输出和 4 字节 DONE 标记。没有把输入的 UART 到达间隔、定时器抖动或真实外设延迟当成可控变量。该实验适用于顺序采样和有界通知，不能外推到连续突发输入或要求确定截止时间的任务。

三种组合使用同一组函数和服务号。外部只约束告警字节和顺序，内部允许以下差别。

- 协作事件在 reader 返回后再运行通知回调，复用其共享栈空间。
- 抢占事件的通知优先级更高，可以立即嵌套到 reader 上。两种事件都保留一个驱动栈和同一个 Highest 排序策略。
- 线程组合包含驱动和最多两个短生命周期线程。线程控制器创建与回收任务，三者均为同优先级。驱动通过让出和完成检查等待整批结束。任务属性实验保留相同调度器和业务函数，借用属性传给 black_box，避免未观测字段被整个消除。

每个 reader 和通知工作函数在完成前均发出三次逻辑 tick，一共 144 次。线程把这些请求交给 Multi 的 tick 路径。事件组保留相同的调用点，无需维护线程预算。这个时钟使工作量可重复，无法给出真实中断延迟。时间片 4 在本负载下没有用尽，不能据此断言较大时间片始终更好。

## 一次改变一个选择

| 对照基线 | 变体 | 改变的选择 |
|---|---|---|
| cooperative | preemptive | 事件到达是否抢占 |
| cooperative | event_bitmap | ARM 启动栈的 Heap 换成 Bitmap |
| cooperative | thread | 执行模型，连同它需要的栈和控制器 |
| thread | linked | 单级 FIFO 的存储从数组换成链式 |
| thread | slice1、slice4、clockless | 默认两次逻辑 tick 的预算换成 1、4 或无预算 |
| thread | packed、attributes | 默认无附加属性，分别加入 Packed 或 Attributes |
| thread | thread_bitmap | 仅改变启动栈分配器 |
| thread | freelist | 仅将短生命周期任务的逻辑栈块从 Fixed 换成 FreeList |
| thread | sparse | 单级数组队列换成按需分配的稀疏队列，包含配套动态堆 |
| sparse | retained | 保留空队列供下一批复用 |

启动栈头固定 16 B，栈体固定 1024 B。线程控制器按分配出的逻辑偏移映射到真实栈块，不以任务编号推断物理地址。启动栈、线程栈块记账和稀疏就绪队列的动态堆是三种不同资源。无堆配置的堆列记 0。sparse 和 retained 静态 RAM 已包含 1024 B 动态堆保留区和相应记账开销，不能再把动态峰值加到静态 RAM 里。

[差值表](../../results/architecture-p6/matrix/delta.csv)给出每行的实际基线。跨执行模型比较包含工作分发、创建、同步、回收和资源布局等配套差异。配置切换使用同一个工程和预先声明的 Cargo features，配置行放在同一份 TOML 中。[构建记录](../../results/architecture-p6/matrix/build.json)保存输入文件哈希和每个镜像哈希。逐次检查被跟踪源码、清单、锁文件、汇编和链接脚本，切换已有组合无需改写文件。该计数不包括实现新模块、编写测试或初建配置表的成本。

## 测量与核验

1. 每种合法组合独立构建，运行三次普通启动和三次带指令跟踪的启动。普通启动退出前用 QMP 保存完整 8192 B SRAM。栈地址由 ELF 节与链接布局确定。启动时以 0xA5 填充，按最高被改写位置计算水位。每个 PSP 分列，独立峰值不能相加当作同一时刻的活动栈。MSP 固定预算 2048 B，包含启动期。
2. Flash 计入只读装载内容和 .data 初值。静态 RAM 不包含 .stacks 和 MSP 预算。记录栈区总预留和各栈实测水位。堆在业务完成后读取 live、peak、allocs、frees、failed，要求分配失败数为零。保留策略的 live 是队列仍拥有的内存。
3. 固件内 17 个 32 位计数器分别记录服务与切换。计数、逻辑时钟、检查和固定输入均会产生开销，各配置保留相同观测点。不要把实验镜像大小与生产 Monitor 直接相减来估计框架开销。
4. [Windows QEMU 插件](../../tools/trace_sp.rs)在 p6_services 编译模式下，逐条计数并在异常边界记录上条与当前 PC、SP、R0、PSP 和异常号。每条为小端 Q6I，最后另附一个 64 位总数。SVC 入口的 R0 为服务号。返回时若 PC 没有继续执行原 SVC 后一条指令，或 PSP 没有恢复到入异常时硬件压栈前的位置，计一次执行上下文切换。同栈兄弟事件也可通过 PC 变化识别。这里假定 Thumb SVC 占 2 B，硬件基本帧 32 B，栈 8 B 对齐，无浮点扩展帧。与固件各服务切换计数逐项核对。
5. 服务指令数为首次执行异常处理指令至返回线程态第一条指令前的客体指令数。启动 SVC 独立列出，排除最终 DONE 串口写，保留一次完成快照。包含软件保存恢复、计数与检查，不含硬件自动压栈周期。它不是实板周期或墙钟时间。三个重复样本的各项统计必须一致才输出汇总。每个配置目录保存 ELF、三组 UART 和 RAM、三份跟踪原始记录。

| SVC | 作用 |
|---|---|
| 0、7 | 更新、读取告警阈值状态 |
| 1、2 | 发起工作、完成回调或终止线程 |
| 3、4 | 读取样本、写串口 |
| 6 | 逻辑时钟 |
| 9 | 等待本次采样结束，线程仍忙时主动让出 |
| 12 | 完成检查与堆快照 |

## 复测命令

从仓库根目录执行。构建和运行需要本地 Rust 交叉目标、QEMU 9.2.4 Windows x64 及 Python 3.11 以上。最后一条仅使用 Python、pyelftools 及归档数据。使用独立检出运行写入命令，避免覆盖原实验。

~~~powershell
cargo fmt --manifest-path systems/matrix/Cargo.toml --check
python tools/p6_matrix.py build
python tools/p6_matrix.py lint
python tools/p6_matrix.py reject
python tools/p6_matrix.py run
python tools/p6_matrix.py trace
python tools/p6_report.py capture
python tools/p6_report.py check
~~~

[拒绝记录](../../results/architecture-p6/matrix/reject.json)要求 cargo check 返回失败且主诊断与配置表逐字匹配。格式化器和链接器错误不能算作成功拒绝。linked 与 untimed 在当前适配器中不能组合，原因是公开的链式队列构造入口使用计时预算。该限制不代表链式队列在原理上必须使用时间片。
