# P10.16 通用陷入分派与同步接收

以 [P10.15 组装审查](../p1015/TABLE-VI.md) 对应的 `23af5d17` 为基线。目标是让独立开发者复用陷入分类和定长分片处理。保留直写 Policy、原有映射器和注入器，Gateway 的请求、等待队列和缓冲区所有权留给第二阶段。

## 接口与实现边界

原版 Execution/Sources/Execution/Common/Dispatcher.hpp 由 Switcher 取得标识符，通过 Mapper 选例程，切换前执行 Injector。这里保留 [tt-modules 的 Dispatcher](../../modules/src/dispatcher.rs)，不在上层复制上下文切换。新增的 [machine 适配器](../../composition/src/machine.rs) 只衔接底座的 Trap、Context、Action 与构件的服务键和事件结果。

- 开发者选择 `tt-composition/machine` 并实现 Routes，指定 `type Key = Op`，提供 service，以及需要的 receive 和 tick。选 `Startup::State = Routed<Driver>` 时按类型静态分派。默认中断分支、保留服务号与键转换失败均拒绝并恢复当前槽。键转换不能覆盖 0–15。activation 将立即处理、排队与失败映射到动作。槽号与服务权限仍由系统指定。Monitor 与 Actuator 只有一个机器槽，事件 ID 和机器槽号分开。
- 适配器是可选的上层接线。若把该部分直接放入 tt-modules，会让通用算法依赖机器 ABI。不开 machine 时 tt-composition 仍仅依赖 tt-modules。开启后新增到 tt-startup 的单向依赖。tt-startup 和 tt-modules 均无新增依赖。更新 [全特性依赖图检查](../machine.mjs)，默认依赖另由 cargo tree 核验。无新增第三方依赖。
- 原版 Kernel-Moisture/Sources/UART/PL011.hpp 的 receive 在数据不足时忙等。新 [FrameReceiver<N>](../../modules/src/services/mod.rs) 接收外部非阻塞字节源与同步解码函数。长度由 const 泛型确定，构造时编译拒绝零长。数组与进度由实例持有。读不到下一字节就保留进度并返回 None。完整帧先复位，再借给解码器。拒绝一帧后继续，成功即停。解码结果的类型不带该次临时借用。无堆分配。
- [Input](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 保持原接口，只选 8 B 和协议 decode。接收器不识别消息、不重排字节、不扫描魔数。丢字节后重新同步、持续到达坏帧时的处理预算、DMA 和异步外借均不在本轮范围。Gateway 继续走 [直接 Policy 与服务表](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs)。

## 前后对照

[逐行清单](results/table-vi.json) 复用 [P10.15 统计函数](../p1015/table_vi.py)，只为旧工具添加脚本入口保护。每台完整计入系统侧共享实现，包括 Gate 的服务端逻辑。表中两列均为 P10.15 → P10.16。

|节点|实质组装行|所选物理行|
|---|---:|---:|
|Monitor|76 → 64|107 → 89|
|Actuator|84 → 69|116 → 95|
|Gateway|98 → 98|134 → 134|
|独立交付求和|258 → 231|357 → 318|

实质行总和减少 10.5%。两事件节点共享 Input 和 event_port 的计入部分从 14+19 降到 5+14。按三节点共用一份去重为 225 → 212 行。Monitor 专用部分 43 → 45，Actuator 含 Gate 为 51 → 50。主要收益来自共享机制复用。不能把与论文表 VI 原值的差额解释为开发时间差。

|范围|非空非注释行|函数定义|分支|循环|短路表达式|
|---|---:|---:|---:|---:|---:|
|核心|3072 → 3143|286 → 293|143 → 149|18 → 19|90 → 90|
|系统接线含协议|434 → 417|38 → 40|36 → 31|7 → 6|8 → 8|
|合计|3506 → 3560|324 → 333|179 → 180|25 → 25|98 → 98|

核心多一个公开 trait，一个条件编译位置，声明宏仍为 7，unsafe 词法行仍为 43。总体增加 54 行（1.54%）。采用 [scope.py](../tools/n21/scope.py) 统计，未将测试和展开后的代码计入。该指标不等同于 TCB 健全性证明。

## 替换和资源

同一套分片输入，ARM 用 LM3S811EVB QEMU，IA-32 用 v86。每格为 ARM Flash / IA-32 加载字节。ARM 汇总有内容的分配节，IA-32 汇总 PT_LOAD 文件字节。见 [混合试验](results/probe.json) 和 [正式构建](results/recipe.json)。

|系统|旧分派、旧接收|旧分派、新接收|新分派、旧接收|新分派、新接收|
|---|---:|---:|---:|---:|
|Monitor|2190 / 3901|2184 / 3885|2200 / 3869|2194 / 3853|
|Actuator|2096 / 3913|2094 / 3913|2076 / 3929|2074 / 3929|

两条路径可独立切换。对照显示 Monitor 的 ARM +4 B 来自分派变化 +10 B 和接收变化 −6 B，Actuator 的 IA-32 +16 B 在只改分派时已经出现。该归因针对整条路径与优化后的布局，不能分摊到单个 Rust 语句。没有为消去几个字节增加平台特判。Gateway 加载量保持 3896 / 5988 B。

|节点|ARM / IA-32 BSS，前后相同|ARM 内核峰值|任务峰值和|联合峰值|
|---|---|---:|---:|---:|
|Monitor|80 / 22720|64 → 56|304 → 304|344 → 336|
|Actuator|64 / 22704|72 → 64|176 → 176|248 → 240|
|Gateway|232 / 35156|136 → 136|888 → 888|1000 → 1000|

栈预留不变。SP 观察结果只覆盖当前负载。ARM 回执一致。IA-32 两事件节点启动帧里的地址随镜像布局变化，按 ELF 的 tt_stacks 验证，业务字节一致。未用 QEMU 时延推测执行性能。

## 验证与复现

- [49 项主机测试](results/host.txt) 包括所有 256 个服务号、不同中断、事件动作、分片、坏帧续收、独立接收器及单字节帧。ARM 拒绝缺少 TryFrom 的键和零长度接收器。
- 从冻结提交取回旧接收或旧事件分派，在临时副本交叉接线。两端各跑两个节点、两种混合方案，加上六个正式串口验证。临时探针确认两端的 Monitor 和 Actuator 保留分派桥与接收标记，Gateway 仅保留既有服务表标记。探针镜像不用于资源测量。仅对被标记路径作裁剪结论。
- 使用原有 Windows 工具链及 N30 的模拟器依赖。在仓库根执行，脚本自动回收临时目录。只检查已归档数据时运行末行。静态统计切片对应本轮版本。未修改底座、上下文 ABI 和 Gateway 传输协议，不重复完整四系统性能实验。

```powershell
python -B experiments/p1016/check.py experiments/p1016/results
python -B experiments/p1016/check.py experiments/p1016/results --probe
python -B experiments/p1016/report.py
```
