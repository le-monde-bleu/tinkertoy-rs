# P12 永久任务的资源身份、写权与批量交付

基于 P11 `0edf15e4`，回归输入取 P10.16。只改动通用服务和灌溉系统。默认逐字，Gateway 构建用 `--features boot,batch` 选择批量。两种配方均保留原业务处理函数和机器调用者写回路径。

## 两个反例如何收口

1. **旧编号取新帧。** [Pool](../../modules/src/services/pool.rs) 用域类型区分用途，借用活槽区分同型池实例和槽，非回绕代次区分同槽请求。槽含原子状态，非零尺寸，借用期间池不能移动。Ticket 可复制，只能定位。领取还须独占借用对应 Receiver，成功返回自有数组，释放后旧票据失效。
2. **替换后提前唤醒。** [ReaderSet](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 掌握帧边界。Sink 仅接收字节和发布调用。P11 的单字节策略即使只保留首字节，也无法在第一个字节触发唤醒。实际 Writer 独立检查完整长度，失败归还原写权。自定义 Sink 仍可能丢数据、阻塞或 panic，协议不保证任意实现的业务正确性。

[Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs) 私有持有池，按真实调用者分配三个永久接收端。19 只返回本任务槽号，重复 attach 被拒。17 只传代次，所有者从 Context.current 核对当前任务后选槽，成功签发才阻塞。16 保留启动，18 只在逐字表中。调用者没有通过服务指定目标槽的入口。所有者本身能签发写权，必须限制池引用的可达性。Receiver 可以移动，绑定依赖系统保管它，类型系统不识别 CPU 当前任务。

每槽一个原子字，0 未绑定。对 k = 0, 4, 8, …，空闲 k+1 → 已请求 k+2 → 写入 k+3 → 就绪 k+4 → 下一空闲 k+5。申请与领取用唯一接收端串行化，签发用 CAS，完整发布按值消耗 Writer。Release 发布配合 Acquire 领取，使 Relaxed 字节存取在交付边界有序。按字节复制到自有数组，无堆、无跨 ABI 指针。32 位编码每槽可成功交付 1,073,741,823 次，长期高频部署需评估寿命。

槽满返回 Busy，越界、重复绑定、非法签发和领取返回 None，代次耗尽返回 Exhausted。凭证丢失、请求放弃或写入者退出时保持占用，禁止靠超时回收。永久任务示例遇到意外失败停止，不提供在线恢复。动态撤销、设备停写和重启后重绑定不在本轮保证内。

## 同输入实测

|Gateway|ARM Flash / BSS (B)|IA-32 PT_LOAD 文件字节 / BSS (B)|ARM 活动栈内核 / 任务合计 / 联合峰值 (B)|ARM 跟踪指令|
|---|---:|---:|---:|---:|
|P12 逐字|3884 / 232|6084 / 35156|136 / 888 / 1000|49264|
|P12 批量|4220 / 280|6372 / 35204|144 / 912 / 1032|40271|

同轮批量少 8993 条指令（18.3%），每帧省去 8 次逐字调用，增加首次绑定、凭证和原子操作。ARM Flash +336 B，IA-32 +288 B，两端 BSS +48 B，三个槽新增状态字及写入进度等元数据。ARM 联合峰值 +32 B。常量 EMPTY 让不可复制写权也能原地静态初始化，避免引入运行时数组构造循环。指令数限本组 QEMU 跟踪窗口，不折算周期或墙钟性能。

按 experiments/tools/n21/scope.py 的 metrics 计 Rust 与 .s，截去 cfg(test) 尾部。foundation、modules/src、composition/src 合计 3143 → 3260 行，函数 293 → 303，分支 149 → 153。灌溉接线 417 → 495 行。底座 993 行，unsafe 计数 43，均未变。独立批量 LCS 审计中仅 tt-startup 命中，ARM 70/199，IA-32 69/200。审计用独立 IR 构建，IA-32 为 6360 B，表中采用实际运行镜像 6372 B，不混用两个产物。

## 复验

仓库根目录执行，沿用 P10.16 的 Windows 工具链、相邻工作树模拟器依赖与 Python 环境。

- `python -B experiments/p12/host.py`。独立 rustc 正例 1、拒绝 8，见 [下游诊断](results/downstream.json)。[宿主](results/host.txt) 和 [Miri](results/miri.txt) 使用同一组[测试](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/batch.rs)，含 0–31 分片切点、全一字节帧、FIFO、背压、并发发布、同型异池、跨任务、重放、凭证遗失及代次上界。Miri 覆盖所执行的交错。
- `python -B experiments/p12/check.py`。从固定版本导出后覆盖当前 modules 和灌溉系统，核对底座未变。[两端六个镜像](results/machine.json) 各按原分片发送九帧并比对逐帧回执。Linked 替换就绪队列，同时在临时副本注入原始调用 18、未申请的 17、带非法参数的 19，均须拒绝。该镜像带探针，不计入开销。检查 ELF 池符号按需出现、无常见堆入口，并结合固定数组源码判断。原任务恢复由当前任务断言、原接收端持有的票据和业务回执共同核验。
- [逐字](results/word.json) 与 [批量](results/batch.json) 的 SHA-256 对应运行镜像，同名 gz 保存 SP 轨迹。[LCS](results/lcs.json) 复用 P10.11 的展开和依赖审计。无新增底座接口。未重复无关应用的运行基准。
