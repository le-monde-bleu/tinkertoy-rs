# E1 · Safe Rust 有界缓冲池与 Gateway 批量交付

分支 `experiment/p10.16-safe-gateway-pool` 从标签 `phase1-p10.16`（d80a3031）分出。P10.16 验收归档在 [d1d25694](https://github.com/le-monde-bleu/tinkertoy-rs/tree/d1d25694/experiments/final)，独立优化对照为 [P10.14](https://github.com/le-monde-bleu/tinkertoy-rs/tree/07be44d1/experiments/p1014)。本实验只改浇水系统的 Gateway 接线与测试，保留原线程数、应用转换、就绪与等待队列语义、串口及发送 ABI。

**结果。** 相比 P10.16，完整窗口指令中位数下降 30.2%，测得的指令量与 P10.14 接近。底座逐文件一致，核心 unsafe 行仍为 43。代价是 ARM Flash 增加 60 B、静态 RAM 增加 24 B、此次联合栈峰值增加 24 B。不能从 33 条的中位数差距推断普遍快于 P10.14。

## 机制

- [Gateway](../../systems/irrigation/src/gateway.rs) 仍由三个永久工作线程调用 RECEIVE。系统根据 Context 中的真实调用者选择槽，拒绝主任务、非零参数和忙槽。[底座](../../foundation/common/port.rs) 的 finish 修改原调用者的保存帧，即使即将恢复另一个任务。因此可借用现有 32 位返回值交付槽号，不需要把地址或跨陷入的引用交给底座。
- [缓冲池](../../systems/irrigation/src/gateway/pool.rs) 为每个任务预留一个 32 B 槽。FREE → FILL 通过原子比较交换签发唯一 Writer。Writer 不可复制，短借用 `push(&mut self)` 累积字节，满帧才可 `publish(self)`。[Readers](../../systems/irrigation/src/lib.rs) 用 Option::take 移走写入凭证，先发布再唤醒。重复发布被 Rust 拒编。
- READY → READ 只有一个消费者能成功。Acquire/Release 控制发布、领取和复用，原子字节使用 Relaxed，避免自建 UnsafeCell 和手写 Sync。一次领取复制到独占的 Frame 后释放槽，旧帧与下次写入分离。接收路径少八次 WORD，P10.14 仍有一次批量读取陷入。发送仍为原有 32 B 分块方式。
- 这里的所有权转移包含不可复制的写入权和工作线程持有的整帧副本。它有一次复制。槽号可复制，不能充当不可伪造的身份凭证。依赖私有模块边界、永久任务和受控接线，槽内状态只保证单次领取，无法阻止同模块代码主动取错其他已就绪槽或用旧编号读取新一代。丢弃未发布 Writer 会占住槽。未处理取消、任务重建、DMA、任意第三方策略和多核。
- Readers 改为泛型 `Readers<B: FrameSink>`，系统侧 block 需传入接收构件，删除旧 word() 与服务号 18。旧私有 API 的调用方需迁移。写入方的实际行为仍须遵守“整帧完成后发布”的语义，trait 本身不能证明任意替换实现正确。

## 实验口径与结果

同一主机、Rust 1.82.0、ARM Cortex-M3 QEMU LM3S811EVB 和 IA-32 v86。三个 Rust 版本分别从固定提交导出，实验版只覆盖 3 个生产文件，同长目录、无增量、无共享 target。C++ 用作者源码的本地 UART 修正版 [归档 ELF](../../results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf)，核对摘要并重新运行，未再次编译。IA-32 无对应 C++ 节点。原样 C++ 静态参考为 4272/268 B，不混用其动态值。

### 资源（B）

|版本|ARM Flash|非栈静态 RAM|活动内核+任务|联合峰值|IA-32 加载量/BSS|分片 SVC 次数|
|---|---:|---:|---:|---:|---:|---:|
|C++ 修正|4264|268|84+1208|1068|—|91|
|P10.14|3988|232|136+888|1000|6037/35156|40|
|P10.16|3896|232|136+888|1000|5988/35156|103|
|Safe Rust 池|3956|256|136+888|1024|5777/35179|31|

[镜像记录](results/pool-images.json)按 ARM 有内容的分配节、IA-32 PT_LOAD 文件量统计。ARM 静态 RAM 不含栈。三个独立槽增加原子状态和挂起凭证，净增量包含对齐。原 96 B 数据区由 Readers 移入静态池。任务与内核栈预留不变。联合峰值受异常到达时机影响，独立峰值保持不变。[分片 SP 轨迹](results/pool-sp.json)独立于时延实验，九次请求的 SVC 减少 72，符合每帧少八次。UART 中断到达时机不同，不能用单条轨迹推导最坏栈深。

### 执行性能

[指令样本](results/guest.json)与[无插桩 RTT](results/rtt.json)分开采集。每版每项各 10 组，每组预热 10 次、计量 100 次，四版轮换并反向执行，单在途 32 B CoAP 转 54 B HTTP，逐条校验。合计 8000 个正式样本。指令统计从 UART MMIO 读写点界定，各列独立取中位数。

|版本|首读至末写|末读至末写|接收|末读后至首写|发送|首读至末写 P95|RTT 中位/P95 ms|
|---|---:|---:|---:|---:|---:|---:|---:|
|C++ 修正|3143|2620|524|2195|424|3647|4.041/5.074|
|P10.14|2881|1948|934|1343|604|3549|3.921/5.213|
|P10.16|4081|3143|939|2545|597|4684|4.079/7.165|
|Safe Rust 池|2848|1900|949|1299|600|3510|3.979/6.025|

- 相对 P10.16，全窗口减少 1233 条，末读至末写减少 1243 条（39.5%）。主要收益在唤醒后领取整帧，接收段略增，发送几乎不变。相对本地 C++，完整窗口少 9.4%，首段及发送仍更贵。
- 配对组 RTT 中位数，池版比 P10.16 低 9/10 组，比 P10.14 低 3/10 组，比 C++ 低 5/10 组。主机调度、TCP 和模拟等待混入 RTT。不能视为真机周期。P10.14 源于 P10.13，跨版本有其他接线差异，严格增量比较以 P10.16 为准。

## 安全边界与替换验证

1. [源文件指纹](results/sources.json)及 Git 检查覆盖底座、清单与核心。核心 3143 行、unsafe 43 行，系统接线 417 → 457 行，unsafe 0，词法分支仍 31。P10.14 核心 unsafe 47 行。[展开与 LCS](results/lcs-after.json)显示两端上层无 unsafe 命中，可信 crate 仍仅 tt-startup。Gateway 底座 LCS 相对 P10.16 由 ARM 71 → 70、IA-32 70 → 69，属于带位置 IR 去重变化，底座源码没有缩减。编译器、硬件、原子实现和正确接线仍为前提。
2. 生产代码只用静态数组、栈对象和 core 原子，无新依赖。两端 ELF 查验无所查分配符号。源码与产物共同支持本配方零堆分配，不能外推任意接收实现。
3. [主机 53 项](results/host.txt)、[Miri 8 项](results/miri.txt)和[重复发布拒编](results/rejection.txt)通过。覆盖全部 32 种分片位置、全一值、FIFO、背压、双重领取、交错读写及槽位复用。Miri 只运行主机侧逻辑。
4. [替代接收构件](../../systems/irrigation/tests/pool.rs)用两字节 Pair 验证独立替换和先发布后调度。另在副本将就绪队列换成 Linked，两端[业务回执](results/linked-images.json)不变。替换副本目录不同，仅用于功能验证。未重新评估其他应用的全部组合。

## 复现

沿用[第一阶段工具链](../phase1/README.md)，本地需保留 P10.14 和 P10.16 提交。仓库根执行，第一条输出至不存在的目录，自动清理中间构建。第二条复核当前归档的哈希、原始字节流、栈回放与统计量。

```powershell
python -B experiments/pool/bench.py "$HOME/pool-repeat"
python -B experiments/pool/verify.py
```

本轮按阶段运行后汇总。数据见 [results](results/)。仅作独立实验，未改变 P10.16 基线。
