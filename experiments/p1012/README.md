# P10.12　Actuator 活动栈专项

以[冻结的 P10.11](../phase1/README.md)为优化前对照，生产提交 `d85212af`，综合实验归档 `b8b5e302`。维持原有栈预算、协议、服务号和事件次序。活动栈按同一 ARM QEMU 输入及 SP 重放算法计算，单位 B。IA-32 不推算动态栈。

## 分离两个变量

|Actuator 配置|内核峰值|任务峰值|独立峰值之和|联合峰值|Flash|静态 RAM 不含栈|
|---|---:|---:|---:|---:|---:|---:|
|[本地运行修正 C++](../phase1/results/cpp-actuator.json)|84|216|300|300|3056|225|
|[P10.11](../phase1/results/p9-actuator.json)|96|240|336|336|2330|64|
|[只改发送](results/fixed.json)|96|176|272|272|2144|64|
|[再内联接收](results/final.json)|72|176|248|248|2096|64|

1. [事件端口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/event_port.rs)已经掌握消息数组的长度。让它通过 `write_fixed<const N>` 把长度交给[底座](../../foundation/common/port.rs)，在单态化时限制为 1–32 B。定长和通用入口共用私有 `write_chunks`。8 B 回执只需要 8 B 局部缓冲，变长消息继续按 32 B 分片。没有将协议常量写进底座，也没有把发送地址验证交给调用者。
2. 原峰值落在关阀回执的发送陷阱。固定尺寸使编译器能消除不必要的通用循环和调用帧。任务峰值净减 64 B，其中局部数组尺寸只差 24 B。峰值位置可以迁移，不能将其余 40 B 全归于某个寄存器或变量。新轨迹原始 PSP 峰值 144 B，另计软件保存 32 B。
3. [Actuator](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/actuator.rs)在接收中断和事件完成时都需继续处理可能已到达的帧。只标注 `Driver::drain` 内联，允许复用陷阱处理栈帧，保持分片、缺水告警、待处理事件及返回逻辑。第二步实测内核再减 24 B，Flash 再减 48 B。内联效果依赖编译器，未对所有策略做强制内联。

最终 Actuator 活动栈比 P10.11 少 88 B（26.2%），比本地 C++ 少 52 B。Flash 比 P10.11 少 234 B（10.0%）。没有缩小分配给任务或内核的栈区，不能把峰值下降解释成已释放静态内存或最坏情况保证。

## 影响范围

|应用|ARM Flash|ARM 独立峰值和 / 联合峰值|IA-32 PT_LOAD 文件量|IA-32 BSS|
|---|---:|---:|---:|---:|
|Monitor|2358 → 2190|392 / 368 → 368 / 344|3917 → 3901|22720 不变|
|Actuator|2330 → 2096|336 / 336 → 248 / 248|3960 → 3913|22704 不变|
|Gateway|3896 → 3896|1024 / 1000 → 1024 / 1000|5988 → 5988|35156 不变|

ARM 三份 BSS 仍为 80、64、232 B。使用与基线相同长度的临时构建路径，IA-32 仍可能嵌入不同路径字符串。六份业务流按基线比对，分片及响应一致。IA-32 的 Actuator 和 Monitor 启动帧偏移 4–7 从 1052544、1052512 变为 1052496，均对应新栈区起点。脚本额外按 `tt_stacks + GAP` 检查地址，ARM 间隔 16，IA-32 为 0。Gateway 使用逐字节全量比较。

沿用 [P10.11 指标](../p1011/after.json)，按 experiments/tools/n21/scope.py 的文本计数。核心 3037 → 3045 行，函数 281 → 283，分支 142、循环 18、trait 36、unsafe 43、汇编 12 均不变。短路运算符 89 → 90 来自编译期断言。接线 468 → 469 行，新增一条内联属性。业务源码未改。上述规模不代表机器指令数或完整内存安全证明。

## 验证与复现

- [check.py](check.py) 在 P10.11 的干净副本覆盖本轮生产目录，先去掉 drain 内联属性构建单变量对照，再单独冷构建最终版本。复用 P9 的工作区库测试、依赖方向检查及 UART 回放，ARM 另存原始压缩轨迹和重放结果。新版本重新校验各镜像摘要与轨迹的关联。所有测量不含裁剪探针。
- [probe.py](probe.py) 只在临时副本标记两个入口。[结果](results/probe.json)显示两平台 Monitor、Actuator 只有定长标记，Gateway 只有通用标记。边界长度 1、32 可构建，0、33 均报 E0080。检查诊断构建的路径选择，不以符号缺失证明所有代码均不可达。
- 保留原有 `write(&[u8])`、ValvePort、事件注册和发送服务 ABI。两端仍要求栈窗口内的有效负载，传输同步完成后才返回。未改汇编、栈切换、载荷校验和所有权规则。本轮只针对发送、接收和关联应用，无新增 unsafe，不重跑先前无关调度组合或 Miri 全矩阵。

在仓库根目录按[基线环境](../phase1/README.md)执行，输出到新目录。若构建根路径长度改变，IA-32 尺寸须重新对照。

```powershell
python -B experiments/p1012/check.py "$HOME/p1012-repeat"
python -B experiments/p1012/probe.py "$HOME/p1012-repeat/probe.json"
```
