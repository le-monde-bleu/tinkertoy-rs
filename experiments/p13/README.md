# P13 设备权限与可信边界

以 P12 `b18c2d7c` 为对照。范围限两个单核目标、当前工作区的安装入口和受控接线。底座负责实际设备配置，系统策略决定谁在何时使用逻辑资源。一个物理入口允许多次顺序借用，订阅者可以共享事件信息。没有增加全局设备注册表、硬件访问原语或堆分配。

## 权限从哪里来

|资源|机器事实与授予路径|替换边界|
|---|---|---|
|安装和配置|[install! 与 Machine](../../foundation/common/port.rs) 将一个 Startup 特化到启动和陷阱符号。Config 的 RX 和 TIMER 在初始化时选择使能项。仅声明另一个 Config 不会重新配置设备|安装者选择策略，底座不依赖具体应用。真实中断入口和帧恢复配套保留。配置位也不代表任务身份|
|UART 接收|[ARM](../../foundation/arm/mod.rs) UART1、异常 22，[IA-32](../../foundation/ia32/mod.rs) COM1、向量 36。入口校验后，以本次调用的独占借用将读取操作交给策略。RX 关闭时读取返回 None|Monitor、Actuator 的 Input 顺序重借，Gateway 的 ReaderSet 仅得到本次读取操作。替换帧解析或 Sink 不授予常驻回调。Actuator 的 Done 和 Gateway 的阻塞路径仍可排空积压数据，故保留受信服务策略的读取权限|
|启动发送|底座初始化后在 greet 短借用硬件发送函数，事件系统发握手。基址仍按原协议可见|借用不能留到启动后。不得据此推导地址保密|
|任务发送|任务态 write 通过栈内分片和保留号 4 发送。ARM 检查 PSP 参数范围，IA-32 检查中断帧以上的参数和缓冲区。单次陷阱内串行|任务发送是共享服务，多个工作任务可用。跨分片不承诺整条消息原子。实际应用只得到 SensorPort、执行器业务接口或输入输出切片。Gateway 由 worker 统一发送回复|
|计时器与 IRQ|ARM SysTick 异常 15，IA-32 PIT 向量 32。底座处理向量、屏蔽和应答。[Routed](../../composition/src/machine.rs) 的 tick 只收到被中断任务的槽号，策略可将同一事件分给多个订阅者|订阅没有改时钟、改中断屏蔽或直接取 UART 字节的能力。自定义原始 Policy 仍是授权方，能访问本次 Context。硬件 IRQ 与上层嵌套事件须分别验证|

### 为什么必须改两处底座接口

P12 的 [Context 与 Startup](../../foundation/common/lib.rs) 提供可复制函数指针。只在上层包一层接口，原回调仍可被保存。P13 在实际授予点将 `Context<'a>::read` 改为 `&'a mut dyn FnMut() -> Option<u8>`，将 greet 的发送参数改为 `&mut impl FnMut(&[u8])`。回调只借用栈上的值，Rust 拒绝同时持有两份可用的可变借用，或把它们保存为静态资源。操作可以顺序重复，不能据此推断每次仅消费一个字节。dyn 引用无需 Box，当前发布镜像中未观察到新增指令。更换编译器、LTO 或配方要复验。

迁移外部配方时，重复读取使用 `&mut *ctx.read`，重写 greet 时更新参数类型，Routes::tick 改收 usize。原有 Config、Policy 入口语义和服务号保持。历史实验按原版本运行。

### 哪些入口仍开放

- Device 只在主任务入口构造，不能在下游直接构造或复制。它不是唯一的系统调用权。Device::call 对 0–15 返回拒绝，公开 invoke 对该区间执行 fail-stop。合法服务仍需策略核验调用者，逻辑槽号和普通 Context 值自身没有认证能力。
- tt-startup 仍公开 bind、invoke、wait、write。直接依赖它的代码可使用共享发送服务。硬件读写函数所在的 port 和 hw 模块保持私有。tt-composition 的公开转出来自 tt-modules，未转出原始设备入口。三个应用及 tt-modules 无包依赖，装配代码保管特权入口。只对这组依赖、重导出和回调路径声称受控授权。新增依赖、代理函数或向下转交 Context 必须复审。
- 仅有授权策略负责真正的调度决策，允许安装任意策略时不保证其正确分发事件。无多核、DMA 停写、任意第三方隔离或完整内存安全证明。

## 最小验证集

根目录执行 `python -B experiments/p13/check.py`，环境沿用 P12 的 Node、Rust、相邻工作树模拟器依赖。可单独指定以下步骤，临时副本由 TemporaryDirectory 回收。

|步骤|证据与判据|
|---|---|
|[host](results/host.json)|P12 能导出读取函数，P13 同一代码编译失败。同时占用、借用逃逸、伪造或复制 Device、旧握手签名均拒绝，顺序接收和发送通过。三个应用和 tt-modules 实际尝试直接重导出原始 write 均失败。三个路由测试覆盖 256 个编号、事件处理、两个订阅者及保持接收顺序|
|[machine](results/machine.json)|两端 Monitor、Actuator、逐字和批量 Gateway 共八个原始镜像。逐项核对分片、输入及归一化业务回执。检查 ELF 分配入口、池符号及 Cargo 依赖图|
|[caller](results/caller.json)|临时批量镜像在启动前由空闲任务请求绑定和接收，在每轮申请前由工作任务请求启动和未授权接收。全部拒绝后两端各九帧正常交付|
|[irq](results/irq.json)|仅在临时寄存器探针副本增加只读观测。ARM 服务前后检查 PRIMASK 为 0、IPSR 为 0，陷阱内检查异常号。IA-32 检查服务前后 IF 开、陷阱内 IF 关。两端嵌套事件返回父处理器及定时抢占恢复均通过。额外验证 RX 关闭和 Device 保留编号拒绝。未强制制造不同优先级的嵌套硬件 IRQ，未验证任意初始屏蔽组合|
|[audit](results/lcs.json)|复用 P10.11 展开及 IR 审计。仅 tt-startup 命中。两端各三应用可信 LCS 与 [P12](../p12/results/lcs.json) 相同|
|[paired](results/paired.json)|两版本共用源目录、独立构建目录，逐项核对八组 .text SHA-256、代码及 BSS。P12 与 P13 底座均 993 行，unsafe 计数 43。计入生产 Rust 和汇编，剔除测试尾部|

## 成本

下表为同路径对照，单位 B。各组 P12 和 P13 的 .text 哈希一致，不代表 ELF 所有节完全相同。独立历史归档中 IA-32 文件装载量存在 8–12 B 差异，同路径对照没有复现该差异，因此不将其计为权限成本。未单独判定具体链接差异来源。

|配方|ARM Flash / BSS，两个版本相同|IA-32 PT_LOAD 文件字节 / BSS，两个版本相同|
|---|---:|---:|
|Monitor|2194 / 80|3861 / 22720|
|Actuator|2074 / 64|3937 / 22704|
|Gateway 逐字|3884 / 232|6096 / 35156|
|Gateway 批量|4220 / 280|6384 / 35204|

本轮没有改变池的状态机或上层 unsafe 路径。沿用 P12 的池测试和 Miri 记录，未重复跑旧性能矩阵。硬件行为只由目标端测试支持。
