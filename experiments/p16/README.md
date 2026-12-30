# P16　按构造关系选择保护

以 P15 `46f63455` 为输入。保留 Endpoint、Channel、两槽、两字节帧、单通知、两任务和原 UART 断言。改动限定在 CPU Channel 及其接线。两端均为模拟器实跑。

## 怎么组装

[Sampler](../../systems/sampler/src/main.rs) 选择 `type Port = Direct;` 和 `type Mode = Auto;`，通过 `Bound<Port, Mode, 2, 2>::new()` 构造。生产端使用同一个 `Port::release`。移植时按需导入 [full](../../modules/src/services/full.rs) 中的类型。

|提供者及可见操作|Full（All）|Auto|最小合法 Manual|
|---|---|---|---|
|Direct，发布即交回写权|Separate|InSlot|`Manual<InSlot>`|
|Split，发布后可以暂扣回执|Separate|Separate|`Manual<Separate>`|

- `Select` 的关联类型来自私有 Mapping。外部不能签发新的裁剪依据。未知端口可以显式用 All，经现有受控 API 交回写权，Auto 对未支持的关系拒绝编译。原 `Channel<S,N>` 和 `Full` 默认仍为 Separate。
- 裁剪依据落在能力上。InSlot 的非复制封存凭证只能 give，无法取得 Deferred。Separate 允许 defer 后持有唯一回执，哪怕缓冲池已 READY，管理者也要等 confirm。故障实验只改变归还时机，分别覆盖取消和成功完成。目标端 Split 在同一调用内确认，延迟窗口在宿主和 Miri 中检查。
- 没有全图求解、历史白名单、运行时模式分支或新堆对象。构件可以更换生产算法，必须保留所选归还接口。信任接线持有 Channel 和唯一管理者，向生产者发放指定写权。选择依据只覆盖这两种入口，不能从任意设备代码推导停写。

## 为什么能够共用状态

[Pool](../../modules/src/services/pool.rs) 只接纳 4 的倍数 k 且 k+5 不溢出，最大 k 为 MAX−7。请求、写入、发布和下一空闲为 k+2、k+3、k+4、k+5。因而 MAX 可用作已写满但尚未交回的中间态。只有 finish 消耗完整 Writer 后才写入。该值不能授权 grant、take 或停写。最后合法代次经过封存、发布、取走后，下一次签发返回 Exhausted。

InSlot 没有独立字节表。管理者先匹配活动请求的槽状态字地址、槽号、客户和代次，避免用零大小对象地址标识通道。相同接收者在确认期间独占该槽，签发先写本代请求，旧封存值不能跨代授权。Acquire 观察 Release 发布或中止，正常路径仍由 take 核对完整代次和读取负载。中止的下一空闲值只在 Cancelled 收尾有效。丢失凭证继续隔离。取消仲裁、背压、拒收重试、提交与确认保持 P15 语义。

[Checked](../../modules/src/scheduler/checked.rs) 的 order 是唯一保存域、序号、槽号和接纳顺序的成员表。Fifo 或外部队列仅给出槽号。两者没有共享一张已验证的实例表，因此保留原核验和失败回滚。用另一种队列替换存储算法会改变对照条件，未作为裁剪收益。

## 同输入结果

[原始镜像指标](results/machine.json)均为 B。ARM Flash 包含初始化数据，静态 RAM 不含栈。IA-32 为 PT_LOAD 文件与内存字节总和，含链接布局，不能解读成独立 RAM。

|接线|PIPE|ARM Flash|ARM 静态 RAM|IA-32 文件|IA-32 内存|
|---|---:|---:|---:|---:|---:|
|Direct Full|20|9568|40|13419|44303|
|Direct Auto|16|9528|40|13387|44267|
|Direct Manual|16|9528|40|13387|44267|
|Split Auto|20|9568|40|13419|44303|

- 两端 Auto 与 Manual 的 PT_LOAD 有效载荷串接摘要相同，Split Auto 与 Full 也相同。完整 ELF 摘要不同。两端四组均输出 P15 三行，包括超时停写、拒收重试和一次交付 3300。日志中的 FULL RETRY 表示原测试检查点。
- ARM [Full](results/Full-arm.json) sensor 对 PIPE+16 的三处 strb 在 [Auto](results/Auto-arm.json) 消失。IA-32 [Full](results/Full-pc.json) 对 0x10ad14 的三处字节写入在 [Auto](results/Auto-pc.json) 消失。保留数据写入和槽状态发布。两个信号字节加布局填充共 4 B，ARM tt_state 占 20 B，20+16 仍按 8 对齐到 40。IA-32 .bss 从 30872 降到 30868。
- ARM 任务栈预留 3104（含保护区），内核 2048。[Full](results/Full-sp.json) 和 [Auto](results/Auto-sp.json) 各观察 19 次 SVC 和软件保存，内核、主任务、工作任务水位 48/440/176，联合活动峰值 664。IA-32 tt_stacks 12288，活动峰值未测。只跟踪两种独立加载内容。
- 对比 [P15 归档](../p15/results/machine.json)，P16 Full 因共用身份和进度读取路径等改动，ARM/IA-32 文件净增 156/192。Auto 相对 P16 Full 减 40/32，相对 P15 仍增 116/160。阶段间差值未逐指令拆分。收益仅成立于同版强对照。未发现堆分配入口，foundation 和 composition 源码与 P15 相同。

## 复验

在仓库根目录执行 `python -B experiments/p16/check.py`。可单独传 verify 或 machine。沿用 P15 的相邻工具目录、Node、QEMU、v86、pyelftools，另需 Capstone 5 和 nightly-2025-02-01 Miri。见[工具链](results/tools.json)。以 git archive 取基线后覆盖当前源码，仅在临时副本实例化测试类型和替换配方别名。ARM 复用 P10 插件，按 Sampler 非等长任务栈划界，使用 SVC 而非 UART 中断判据。

[编译](results/compile.json) 1 正 6 负。[宿主](results/host.txt) 14 项含外部队列、代次极限和 Split 延迟。[19 步](results/replay.txt)分别与 P15 一致。[模型](results/model.txt) 对两种存储分别覆盖单槽 55、双槽 2989 个状态，每种共 78429 条边，零偏差。Manual 用关联类型等式和目标加载摘要交叉核对，省去重复枚举。[Miri](results/miri.txt) 定向覆盖并发、旧请求及延迟回执。有限验证不覆盖任意调度交错、DMA、消费副作用或活性。
