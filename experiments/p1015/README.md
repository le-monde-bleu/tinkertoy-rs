# P10.15　简化组装接口

基线为 `5a6c8c7e` 的 P10.13。沿用 [五项补测](../compare/README.md) 的职责边界。P10.14 保留在独立分支。目标是减少三个真实节点重复手写的内容，保留直接实现 Config、Startup、Policy 和自定义映射的选择。

## 开发者实际需要写什么

原版 Kernel-Moisture/Sources/EventScheduler.hpp 通过 Scheduler::Assembler 组合策略和事件处理器，Main.cpp 完成注册与设备初始化。Kernel-Gateway/Sources/ThreadDispatcher.hpp 由服务号映射器配合 Dispatcher 处理请求。这里采用同一原则，将重复的机械步骤交给公共代码，节点继续显式选择行为。

1. [Monitor](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/monitor.rs) 和 [Actuator](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/actuator.rs) 使用同一个 [event_port](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/event_port.rs)。在各自二进制中，模块为本地 Driver 实现 Config 和 Startup。新节点需提供 Driver::new、Policy、Op、HELLO、DEPTH、TIMER。DEPTH 同时传给 Events 与机器配置，避免重复写两个深度。UART、单帧默认栈和空闲入口属于这对节点的共享选择。不同启动要求可直接实现原接口。没有新增框架角色或隐式全局默认值。
2. [handlers!](../../composition/src/lib.rs) 只展开独立的 C ABI 入口，将类型为 () 的处理结果接到共同的发散完成路径。应用调用和完成函数由调用者提供。手写入口仍可与生成入口混用。实际注册顺序、活动 ID、Monitor 的重新绑定、Actuator 的后继帧选择保留在节点里。宏不检查应用是否终止，也不证明应用不能绕过完成路径。
3. [Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs) 在已检查的服务表上调用 [dispatch_to](../../modules/src/dispatcher.rs)，用参数类型推导状态类型，在方法内构造 Request 并向 dispatch_with 传入空钩子。保留动态服务号拒绝、调用者校验、完整帧读取及自定义 Mapper 和 Injector。caller 仍取自 Context，由节点保证来源。未将请求合法性委托给新方法。

```rust
tt_composition::handlers! {
    finish;
    open => demo_actuator::open(&mut Port);
    close => demo_actuator::close(&mut Port);
    alert => demo_actuator::alert(&mut Port);
}
```

## 工作量与复杂度

[统计工具](report.py) 先从 Git 重新计数并断言与 [旧清单](../compare/results/cost.json) 一致。按非空非注释物理行统计，含单独的括号。表中为 P10.13 → P10.15，数据见 [cost.json](results/cost.json)。

|节点|专用内核接线|含共享内核接线，近似论文表 VI|再含客户端、应用端口与入口|论文报告|
|---|---:|---:|---:|---:|
|Monitor|73 → 60|105 → 107|164 → 157|65|
|Actuator|75 → 62|107 → 109|164 → 160|90|
|Gateway|143 → 134|143 → 134|176 → 167|122|
|三节点去重|291 → 256|323 → 303|452 → 417|不适用|

事件端共享内核代码由 32 增至 47 行，含帧解析、事件结果转换和启动。每端少写 13 行，单独交付时各多 2 行，两端一起节省 11 行。Gateway 的 Readers 仅由它使用，故计入专用。生成的应用入口仅计入含客户端的口径，未将宏省下的入口行数算作内核侧收益。论文未给出逐行清单，行数也不能推算工时。

|源码范围|行数|函数定义|分支 / 循环 / 短路|声明宏 / 公共 trait|
|---|---:|---:|---:|---:|
|核心|3058 → 3072|285 → 286|143 / 18 / 90 不变|6 → 7 / 37 不变|
|系统接线含 17 行协议|469 → 434|47 → 38|36 / 7 / 8 不变|0 / 0 不变|
|合计|3527 → 3506|332 → 324|179 / 25 / 98 不变|7 / 37|

沿用 experiments/tools/n21/scope.py 的源码词法统计，未展开宏。新增公共代码 14 行，去重后净减 21 行。函数数减少包含宏生成的入口，不能推出机器调用次数减少。没有新增 crate、依赖边、unsafe、运行时注册表或堆路径。

## 资源与验证

[基线](../p1013/results/unified.json) 与 [本轮镜像和串口](results/recipe.json) 逐项核对。以下单位 B，所有列前后相同。ARM 为带内容的分配节总量，IA-32 为 PT_LOAD 文件字节之和。BSS 与活动栈分列，不进行跨平台加总。

|节点|ARM Flash / BSS|ARM 内核 + 任务峰值之和 / 联合峰值|IA-32 加载 / BSS|
|---|---|---|---|
|Monitor|2190 / 80|64 + 304 / 344|3901 / 22720|
|Actuator|2096 / 64|72 + 176 / 248|3913 / 22704|
|Gateway|3896 / 232|136 + 888 / 1000|5988 / 35156|

ARM 三个 ELF 的 SHA-256 与基线完全一致。IA-32 的 ELF 哈希有差异，加载量、BSS、启动地址和输出相同，不主张逐字节等价。试验中较长临时路径令 IA-32 三个加载量各多 24 B，故恢复原 act- 前缀及相同路径长度。另一个试验以 Option::or_else 改写 Actuator 的后继选择，ARM 增 6 B、IA-32 减 48 B，未简化开发者接口，最终保留原执行路径。这两项为调试观察，不纳入最终对照。

- [主机 45 项测试](results/host.txt) 含新表接口遍历 256 个服务号、零与最大值两种载荷，检查未知路由不触发例程。两平台各三节点使用原分片流核对完整回执，ARM 重放三份 SP 轨迹。
- [替换与裁剪](results/probe.json) 将 Gateway 就绪队列从 Fifo 换为 Linked，两平台 9 个请求响应一致。ARM 对 u32 队列与会正常返回的完成函数分别拒编。临时副本为两个新增入口各插入一个不可内联标记，两个目标中事件入口标记只进入 Monitor 和 Actuator，表分派标记只进入 Gateway。标记用于确认路径选择，不用于体积统计，不外推到任意组合。
- 可信底座没有源文件变更，程序入口仍由原 install! 绑定。新增宏在禁止 unsafe 的两个真实调用方编译，模块仍独立于机器。未改变 ABI、栈边界检查、跨模块所有权或异步协议。未重复四系统性能实验、Miri 或完整 TCB 健全性论证。

## 复现

使用既有 Windows 工具链和同级 N30 的模拟器依赖，从仓库根目录运行。脚本自动回收临时工作区。只核验归档时运行末行。统计切片绑定本轮文件版本。

```powershell
python -B experiments/p1015/check.py experiments/p1015/results
python -B experiments/p1015/probe.py experiments/p1015/results
python -B experiments/p1015/report.py
```
