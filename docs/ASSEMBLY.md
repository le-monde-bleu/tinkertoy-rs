# 第十一轮 · 组件装配能力对照

基线是[第十轮 8a71efa](https://github.com/le-monde-bleu/tinkertoy-rs/commit/8a71efa)。本轮要验证开发者能否只修改装配配置就改变系统行为，以及未选组件会留下多少开销。三个应用跑通只覆盖了少数配置，因此另建组合实验。作者源码由 [reference.py](../tools/reference.py) 固定，未修改。

## 1. 对照原版设计

| 原版机制 | Rust 实现 | 可替换范围 |
|---|---|---|
| [Scheduler.hpp](https://github.com/0xTinkertoy/Scheduler/blob/aeda1941af4f819eed57540ed9b8c55486af6724/Sources/Scheduler/Scheduler.hpp) 中的 Assembler 继承一个策略及多个事件处理器 | [Assembler、Route、Handle、Handler](../components/scheduler/src/scheduler/assembly.rs) 把事件类型映射到处理器，编译时选择实现 | 创建、阻塞、唤醒、终止、杀死、让出、调整自身或他人优先级、计时器、配额耗尽均可单独绑定。Countdown<X> 显式指定到期回调 X，直接发送 QuantumExpired 则使用该事件自己的绑定 |
| SchedulerTraits、Provides…、TaskConstraints | 处理器必须满足 Handler<S,E>，调用方要求 Handle<E>。Schedule 和 Fits 检查任务槽与优先级层数 | 未绑定服务无法通过装配接口调用。错误的处理器在要求该能力时被拒绝。重复绑定直接冲突。旧 Multi::handle 仍供已有系统使用 |
| [PolicyMaker](https://github.com/0xTinkertoy/Scheduler/blob/aeda1941af4f819eed57540ed9b8c55486af6724/Sources/Scheduler/Policy/PolicyMaker.hpp) 创建和销毁各层策略 | [Multi](../components/scheduler/src/scheduler.rs) 可用单 FIFO、静态多级、Lazy 或启用 alloc 的 Sparse。Lazy 在一层首次入队时向工厂请求比较函数，清空或整体释放时通知销毁 | Lazy 在裸机保留固定索引和每层函数指针，支持运行时异构排序。Sparse 的堆分配、虚接口和稀疏映射仍只在主机验证 |
| [TaskControlBlockComponents](https://github.com/0xTinkertoy/Execution/blob/22df9e9ab55ab9e7d325504b614452e038280908/Sources/Execution/Common/TaskControlBlockComponents.hpp) 组合栈、标识和优先级 | [Controller](../components/task/src/controller.rs) 接受调度器和 Properties 类型，Fields<I,L> 可选两个整数域或空类型，保留原有默认类型 | 控制块可裁剪附加字段。调度槽仍维护级别和时间片。u32 字段用于比较布局，控制器输入仍为 u8 |

[ARM 生命周期示例](../systems/lifecycle/arm.rs)采用以下配置。创建时比较两任务优先级，唤醒时重新选择。应用只需自行退出，因此新增 terminate()，无需为了退出同时绑定外部 Kill。

```rust
tinkertoy_rs::schedule_profile!(Lifecycle {
    Create => Higher,
    Wake => Balance,
    Block => Standard,
    Yield => Standard,
    Terminate => Standard
});
```

应用通过 Assembler::new 包装 Multi，然后交给 Controller::assemble。旧构造函数继续可用。自定义处理器可接收底层调度器，例如[准入测试](../tests/assembly.rs)在拒绝创建后重新分配同一块栈。处理器必须在返回错误时保持原状态，类型系统不证明自定义代码遵守这个约定。

## 2. 双端调度实验

[C++ 探针](../tools/assembly/matrix.cpp)实例化作者的 Scheduler::Assembler、SchedulerTraits、STL 队列和事件处理器。[Rust 探针](../tools/assembly/matrix.rs)从相同输入独立生成轨迹。两端没有共用调度实现。

| 变量 | 取值 |
|---|---|
| 就绪队列 | FIFO、最高优先级优先 |
| 创建 | 继续当前任务、运行两者中优先级较高者 |
| 唤醒 | 继续当前任务、重新入队并选择 |
| 计时器 | 保持当前任务、每次轮换、两次 tick 耗尽后重装并选择 |

全因子共 2 × 2 × 2 × 3 = 24 组。A–D 编号为 0–3，优先级依次为 1、3、2、0。初始运行 A，依次创建 B、C、D，阻塞当前任务再将其唤醒，触发三次 tick，主动让出，再连续结束三个任务。每一步记录所选任务，得到 12 位编号串。另记录四个任务的剩余配额。Rust 在终止前读取，C++ 在终止后从尚存的任务对象读取，其终止处理器仅出队。所有优先级互异，避免将 STL 堆的同级顺序误当作稳定排序。

**[24 组结果](../results/2026-12-18-assembly/matrix.csv)全部一致**，共比较 288 个选择点和 96 个配额值。它们属于同一组内的连续状态，不能视作独立统计样本。第十轮的[另 24 项观察量](../results/2026-12-18-assembly/cases.csv)也复跑通过，包含同级唤醒等边界。

一个有区分力的例子是配置 2 和 3。两者都用 Higher，创建 B 时均切换到 B。B 阻塞后，FIFO 选择先排队的 A，优先级队列选择 C。旧的调度器只检查队列中是否存在更高层，单 FIFO 的层号固定为零，无法表达这组选择。现在 Higher 直接比较当前与新建任务，仅把落选者交给队列。创建决策和后续出队顺序可以分别选择。

## 3. 组合约束与资源生命周期

- [C++ 编译探针](../tools/assembly/constraints.cpp)和 [Rust 编译探针](../tools/assembly/constraints.rs)各有一个合法对照。双方均拒绝缺少计时器服务及不具备优先级的优先队列任务。C++ 缺服务项使用作者的 ProvidesTimerInterruptHandler 做静态断言。Rust 优先级项使用泛型 Kernel，Multi 的优先级来自槽位。
- Rust 还拒绝把 Higher 用于 Tick、重复绑定同一事件、控制器与调度器槽数不符、FIFO 容量与调度器不符。[检查脚本](../tools/assembly/run.py)同时检查失败退出码和预期诊断片段，见[编译记录](../results/2026-12-18-assembly/constraints.csv)。这些反例只验证指定约束。上游两个 concept 的 missing-requires 警告仍存在。
- [控制器测试](../tests/assembly.rs)在同一线程管理逻辑上交叉切换 3 种分配器（Fixed、FreeList、Buddy）、3 种属性（空、双 u32、默认 Attributes）和 2 种队列（FIFO、Lazy）。18 组各运行 8 轮，共 144 轮。每轮检查构帧失败回滚、创建与抢占、阻塞、唤醒、外部杀死和自身退出，下一轮再次使用原有两槽。另测自定义创建拒绝、策略销毁和重建、优先级与配额事件。该矩阵是 Rust 内部回归。
- ARM QEMU 先将四个任务送入两层，实际检查第 3 层按编号降序、第 1 层按 FIFO 出队，预期 3、2、0、1。随后用同一工厂类型运行六轮生命周期。此实验没有给板端引入全局堆。

## 4. Cortex-M3 裁剪实验

[原版对象](../tools/assembly/layout.cpp)和 [Rust 对象](../tools/assembly/layout.rs)均交叉编译，读取 ARM ELF 符号长度。任务只含独立栈指针，再按顺序加入两个 32 位属性。未计入栈内容、就绪队列节点和分配器后备区。

| 对象 | C++ 字节 | Rust 字节 |
|---|---:|---:|
| 仅栈指针 | 4 | 4 |
| 加标识 | 8 | 8 |
| 再加优先级 | 12 | 12 |

[布局数据](../results/2026-12-18-assembly/layout.csv)还显示 Rust 四任务四层 Multi 和包装后的 Assembler 都是 140 字节。固定池四槽 Controller 从双属性的 244 字节降至空属性的 212 字节，正好减少 4 × 8 字节。两种语言的简化任务都能裁剪属性，不能将此收益归为 Rust 独有。

[代码探针](../tools/assembly/flash.rs)使用 thumbv7m-none-eabi、opt-level=s、fat LTO、一个代码生成单元，从 probe 入口链接。下表只统计最终 ELF 的 .text，不含其他节，也没有在板上执行这些尺寸探针。

| 配置 | .text 字节 |
|---|---:|
| 直接调用 Multi::handle 创建任务 | 478 |
| 只装配创建 | 478 |
| 装配创建和计时器，只调用创建 | 478 |
| 两条可达路径，计时器保持当前任务 | 488 |
| 两条可达路径，计时器倒计时，按类型分派 | 622 |
| 同样倒计时，经共享枚举入口分派 | 1036 |

**发现与修复**　最初把类型化调用转回共享的 Multi::handle。创建和配额耗尽两种事件都可达时，ARM 符号中仍保留 548 字节的通用 handle。现在类型化路径直接调用内联的状态转换，让编译器先消除无关分支。保留 ViaEnum 作为共享入口对照。两路径探针减少 414 字节，约 40%。[机器码摘要](../results/2026-12-18-assembly/flash.csv)中前三项完全相同。该结果不能推广到所有配置，强制内联在大量事件同时可达时也可能增加代码体积。没有测量 C++ 对应探针的机器码、运行时间或能耗。

## 5. 复算与范围

基线工具为 rustc 1.82.0、主机 g++ 15.2.0、ARM g++ 11.3.1。需要固定版本 target/ref、交叉工具链、pyelftools 和仿真器。默认校验存档，明确指定 --write 才重建对应 CSV。更换编译器可能改变诊断、布局和机器码摘要。完整运行命令及输出见[验证记录](../results/2026-12-18-assembly/validation.txt)。

```powershell
python tools/assembly/run.py
python tools/audit/run.py --host
cargo test
cargo test --all-features
python tools/build.py --probes
python tools/probes.py
python tools/ia32.py
python tools/build.py
python tools/uart_trials.py --live target/assembly/recheck.json
python tools/verify_archive.py 2026-12-18-ia32
```

串口输出需要新文件名。[串口回归](../results/2026-12-18-assembly/live.json)沿用第八轮修复的 cpp-uart 和 cpp-uart-idle。双端调度及控制块布局实验直接编译作者源码。probes.py 还检查已有 eval 和 stack-exp 镜像的栈基址，这部分没有重新测量活动栈。

[统计脚本](../tools/audit/run.py)已递归纳入调度子模块。[同口径统计](../results/2026-12-18-assembly/modules.csv)中 Rust 核心由 1709 增至 2092 行，含打印和 ARM 板级由 2612 增至 2995 行。增加的 383 行包括调度 271 行、执行 112 行。C++ 仍为 6943 行。源码增量与链接后的单个配置开销应分开解释。

本轮支持所测维度独立组合，未穷举作者所有策略、事件间交互及异常序列。常驻属性与调度器状态仍有区别，取消任务中的优先级字段不会消除调度槽里的级别。未验证的还有完整动态堆策略在裸机上的行为、全部用户自定义组件的正确性和多事件配置的性能。原有三个应用沿用各自的专用调度路径，本轮装配接口在独立生命周期镜像中验证。
