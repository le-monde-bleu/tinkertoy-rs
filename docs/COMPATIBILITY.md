# 第十轮 · 内核构件兼容性与回归

本页保留第十轮记录。复算该版本请使用提交 8a71efa，最新调度与控制器装配实验见[第十一轮](ASSEMBLY.md)。

以[第九轮提交 ba85fa8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/ba85fa8)的[逐模块审计](KERNEL_AUDIT.md)为基线。主机编译 [reference.py](../tools/reference.py) 固定的原版头文件和 Print.c，未修改作者源码。ARM 串口回归单独使用已修复的 C++ 镜像。两类实验回答的问题不同。

## 直接对照

[修复前](../results/2026-12-18-audit/cases.csv)九个观察量中四个一致。[修复后](../results/2026-12-18-compat/cases.csv)原九个全部一致，新增十五个也一致。多行可能来自同一执行序列，24/24 不能换算为内核复现率。

| 观察量 | 原版和当前 Rust 的共同结果 | 实现与取舍 |
|---|---|---|
| 自身降到等待者同级、唤醒同级 | 均选择 B。此前 Rust 都继续执行 A | [Multi](../components/scheduler/src/scheduler.rs) 的抢占路径将当前任务排回队尾再选择。保留协作模式，创建同级任务仍保持 FIFO |
| 空闲唤醒、FIFO 首项 | B、A | 原行为保持 |
| 批量唤醒 B、C 后收尾 | B → C → A | 作者用空指针区分中间调用和收尾，Rust 接收切片，预检整批后只选择一次 |
| 两个任务、时间片为 2 | 首 tick 仍是 A，余额 1。次 tick 切到 B，排队的 A 已恢复到 2 | 余额从调度器移入槽位，抢占保留余额，耗尽时先按降级后的级别重装再入队。此前每次选中都重新计时 |
| 常量对齐 | 4 按 3 对齐为 6，9 按 8 对齐为 16 | [Constant](../components/memory/src/memory.rs) 从位掩码改为余数补齐，拒绝零和溢出 |
| 8 字节槽、65 槽跨字位图 | 拒绝 4，接受 8。分配 65 个后耗尽，释放 33 号后重新得到它 | Fixed 和 Fast 严格匹配，默认一个字，可指定字数。原小请求行为移至 Bounded，保留[原测试](../tests/components.rs)的容量和复用断言 |
| 三块取二还一 | 下一次取到尚未用过的块 | [FastList](../components/memory/src/overlay.rs) 为块内单链表加尾指针，释放排尾。try_new 拒绝零长及不整除的区域。Fast 仍是位图 |
| 缓冲区输出 | %+06d 格式化 −123，容量 0、1、4、7、8 均返回 6，逐字节含哨兵相同。A%cB 传入 0 得到 41 00 42 00，返回 3 | [打印](../components/services/src/print.rs) 将格式化与输出分离。串口过滤零字节，缓冲区保留内嵌零并单独终止。sprintf 空间不足返回错误 |

[调度与固定池](../tools/audit/cases.cpp)、[快速池](../tools/audit/fast.cpp)、[C 缓冲区](../tools/audit/buffer.c)与 [Rust 探针](../tools/audit/cases.rs)分别计算结果。自身降级沿用第九轮的后置条件，C++ 直接从同级 FIFO 调用 Balance。时间片比较使用作者的 AutoRecharge 处理器和探针提供的任务类型。编译器对作者 QuantumSpecifier、Quantizable 的 concept 表达式给出 missing-requires 警告，相关约束能否排除全部非法类型没有验证。

## 其余模块与验证边界

| 模块 | 本轮实现及证据 | 仍有差异或未验证的范围 |
|---|---|---|
| 策略装配 | Ready 分离队列与事件处理。默认 Linked 按索引链接，FIFO 可直接尾插。启用 alloc 可用 Sparse、BTreeMap 和每层独立的动态策略，空层销毁。Observe 可嵌套委托。[测试](../tests/compat.rs)覆盖十万级优先级空间、异构顺序、空层重建、回调顺序 | 动态策略在主机验证，依赖分配器。板端仍用静态实现。未逐个移植 STL 实现或所有事件处理器模板，委托只接收事件和编号 |
| 任务生命周期 | kill_many 和 wake_many 在重复或非法目标时无部分修改。Kill 拒绝当前任务，[Controller](../components/task/src/controller.rs) 的自身退出走 Terminate。create_args 按调用适配器逐字取参，参数不足时不分配。[任务](../components/task/src/task.rs)支持外部借用栈、泛型标识及切换前注入链 | Controller 仍限 256 槽，ARM 现有 SVC 仍最多取三个外层参数。通用多参数路径用 X86Call 在主机验证。Gateway 保留常驻线程 |
| 事件与切换 | [Events](../components/execution/src/runtime.rs) 可配置最大 ID、深度和等待槽，测试嵌套六层。ARM 将兄弟事件构帧放在 route 后、异常返回前的注入器内 | 三应用继续使用原先配置和错误返回，未引入 C++ 用户 trampoline、未知服务致命停机或取消参数检查 |
| 内存 | 可复用 BitVector，支持闭区间内双向搜索。Buddy 可由偏移查询占用块并遍历空闲、分裂、已用节点。[Heap](../components/memory/src/heap.rs) 可按基址跳过未对齐前缀，偏移相对调整后的切片 | 保留令牌、显式分配器及 Rust 切片。未提供全局裸指针 kmalloc/kfree，未证明碎片选择顺序一致。Book 的 Block 仍需调用方归还到原分配器 |
| 基础库 | 增加有界打印、回调、十六进制转储，见[测试](../tests/print.rs)。字节序、范围和切片操作使用 core | 保留 4096 字节上限，无 C 可变参数 ABI、全套调试宏或通用 C++ 运行时 |
| ARM | [板级模块](../systems/common/arm/mod.rs) 的 ram-vectors 功能将 23 个初始向量迁到 256 字节对齐的 64 项 RAM 表，其余填故障入口。写回 VTOR，注销 SVC、读回并重注册，随后执行六轮生命周期。print-probe 自动启用 | 默认三应用不支付 RAM 表开销。仅允许更新 11 和 14–63，未遍历所有外设 IRQ。没有真实硬件或 FastModel 新结果 |

### 回归中发现的 IA-32 问题

首次 v86 输出停在 `TRAP A>B>A:42 PANIC`。A 唤醒 B 后，[boot.s](../platforms/ia32/boot.s) 才执行 sti。改为同级立即抢占后，B 在第一次 PIT 中断前执行服务 4，[内核](../ia32/kernel.rs) 要求 ticks 大于零，触发 panic。这个演示只有一个优先级，改用 Multi<2,1,false> 让唤醒只入队，时间片仍为 1，由 PIT 触发切换。保留原断言和串口判据。修复后观察到 `TRAP A>B>A:42 PIT EXIT R3:43 RX? IRQ4 PASS`。跨特权级验证仅针对该演示。

## 测试与复算

[运行输出](../results/2026-12-18-compat/validation.txt)和[串口结果](../results/2026-12-18-compat/live.json)分别记录命令与观测。默认 29 项集成测试，全功能 30 项，各另有一项编译失败文档测试。主机及 ARM Clippy 以警告为错误。ARM QEMU 生命周期六轮，AAPCS32 四组输出逐字节比较。IA-32 v86 另测生命周期六轮、干湿阈值、重复关阀、缺水与补水、非法帧、分片、突发和二进制载荷。

串口两端各执行 Gateway 1000 次请求、Monitor 3 次分片输入、Actuator 32 轮。C++ 端 Monitor 和 Gateway 为 cpp-uart，Actuator 为 cpp-uart-idle。该回归检验已修复行为，不将其计入与未修改作者源码的 24 项对照，也不据此推断性能差异。

从仓库根目录运行。需要已有固定参考源码、交叉工具链、仿真器及第八轮的 C++ 镜像，probes.py 还读取已有 eval 镜像。live 输出需选择未占用文件名。

```powershell
python tools/audit/run.py --host
cargo test
cargo test --all-features
python tools/ia32.py
python tools/build.py --probes
python tools/build.py --stack-exp
python tools/probes.py
python tools/build.py
python tools/uart_trials.py --live target/recheck.json
python tools/verify_archive.py 2026-12-18-ia32
```

[模块统计](../results/2026-12-18-compat/modules.csv)按第九轮范围重算。Rust 核心从 1335 增至 1709 行，含打印和 ARM 板级从 2139 增至 2612 行，增加 473 行。调度增加 192，执行增加 67，内存增加 115，打印增加 45，板级增加 54。原版仍为 6943 行，去重 6464 行。差额由 4804 降至 4331 行。新增行中也有安全检查和不同实现的成本，不能把 473 行全部归为先前遗漏，更不能把剩余差额全部归为语言收益。
