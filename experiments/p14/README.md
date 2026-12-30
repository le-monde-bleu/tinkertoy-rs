# P14 类型状态与两个迁移验证

对照 P13 `b362ca448bdc5638a8e1e802961c49c432cdab22`。本轮追踪“谁有资格做下一步”和“什么事实使这一步能提交”。单个持权者的不可逆转换用移动表达，共享集合和机器状态在运行时核对。

## 主场景的局部状态

[Writer::finish](../../modules/src/services/pool.rs) 核验填充长度。短帧返回原 Writer，合法满帧消耗写权并产生不可复制的 Complete。此时接收端仍不能领取。Complete::publish 按值消费凭证，以 Release 发布，原接收端以 Acquire 领取。丢失 Complete 保留占用。兼容的 Writer::publish 走同一条 finish → publish 路径，无第二套状态转换，也没有为每个字节建类型。P15 的外借、取消和设备停写仍需独立证据。

## 调度器与就绪队列

[Checked](../../modules/src/scheduler/checked.rs) 是可选的单级接纳控制器。N 是槽数，C 是同时可接纳的成员数。每次接纳产生带来源域借用、非回绕序号和槽号的 Member。序号只承担唯一性，使用 Relaxed 即可，队列修改仍要求独占借用。重复、越界、容量满或序号耗尽均拒绝。旧票据即使指向同槽也不会匹配新成员。

- 策略只观察已提交的成员切片，提议结果需重新匹配。首选和末选可独立替换，不承诺公平性。choose 只提名，轮转和撤销显式提交。
- 存储沿用 Ready 和 Fits，增加独立值快照的要求。接纳、撤销、轮转先更新草稿。对另一份快照按预期顺序逐个比对并移除，最后还须为空。只在全部通过后提交。拒绝不改变原成员和顺序，已取出的序号不回退。P11 的无效删除在首次试探时就会被拒绝。
- [独立替换及故障注入](../../modules/tests/protection.rs) 固定策略换链式 FIFO 和紧凑数组，再固定存储换选择策略。注入不删除、漏接纳、撤销误删和轮转丢失。检查剩余顺序与拒绝后继续操作。
- 代价包括 O(C) 成员账本、存储快照和逐项核验。每次成功检查有 C 量级的队列操作，单次操作耗时依提供者而定。Copy 不证明没有共享外部副作用。存储必须满足独立快照和操作终止假设。控制器不能回滚外部 I/O，也不处理 panic。原有 Multi 多级配方没有自动获得该保证。

## 任务控制器与栈分配器

[Workers](../../composition/src/machine/workers.rs) 按槽持有分配器 guard 或静态预留记录。0 为永久管理任务，工作栈延迟初始化。控制器唯一管理这些槽，安装策略必须将真实调用者及同步回执交给同一实例，并只恢复已发布的任务。阶段存储在槽内，跨回调检查当前阶段。每次成功发布用就绪控制器签发的 Member 标识实例。

|操作|提交前提|失败或迟到|
|---|---|---|
|reserve|空闲工作槽，保管 guard，Restart 初始化后仍返回管理任务|占用或越界退回原值|
|initialize / publish|底座完成初始帧写入才从 Reserved 到 Initialized，接纳成功到 Published|提前发布被拒。队列满保留初始化结果，可再试|
|save / retire|撤销成功后停止提名，进入 Retired。当前任务返回 Retire，挂起任务由管理任务 Discard|撤销失败保留成员。Retired 仍持有资源，不能重启|
|quiesce / reclaim|底座清除恢复入口并同步交付回执后进入 Quiescent。核对实例再取走 guard，空槽表示 Reclaimed|无回执不释放，旧票据和重复回收失败|

**关键顺序。** [机器入口](../../foundation/common/port.rs) 在当前任务退出时先由 Frames::select 校验下一帧并保存当前 SP，再清除旧槽，不向退出者写回。挂起任务的 Discard 要求目标与当前及下个任务均不同。两个路径都在清除后才调用 Policy::committed。Restart 则在新帧构造后通知。私有 [FrameCommit](../../foundation/common/lib.rs) 用短借用限制交付时机，只公开槽号和是否有已保存帧。它不携带应用代次，依赖单核串行入口、同步交付、唯一槽控制器和不可绕过的配套接线。异步转送或多核要重新设计。没有将任意上层布尔返回值当作停机证明。

**逻辑与机器证据分列。** 宿主使用实际 FreeList 和 RAII guard，在模块内部模拟延迟的最后保存。即使控制器丢失也不能自动触发活动 guard 的 Drop，故以安全的 ManuallyDrop 保管，只在确认静止后取出。缺证时会损失容量。机器使用[独立配方](../../systems/smoke/src/recycle.rs)的固定栈和代次记录，第一代挂起后撤销，第二代在同一窗口从新入口运行并主动退出。两代均在回执前尝试提前回收，后续核对旧候选、旧领取和重复回收。原任务调用若恢复到旧续点将触发失败。真实裸机验证的是固定栈窗口复用，未将逻辑分配器的偏移当作机器 SP。

## 验收记录

从工作树根目录运行 `python -B experiments/p14/check.py`，也可指定以下任一子项。沿用 P13 的 Windows 工具链和相邻工作树模拟器依赖。实验工具只在临时副本内构建。

|子项|结果|
|---|---|
|[compile_cases](results/compile.json)|2 正、10 负。不能凭 Ticket 跳步、完成后续写、复用写权或发布两次。机器回执不可伪造、复制、保存到静态位置或读取底层地址|
|[host](results/host.txt) / [miri](results/miri.txt)|各 12 项。含 P12 的分片、并发、重放对照和新增的两个迁移场景。Miri 使用 nightly-2025-02-01，覆盖已执行的宿主路径|
|[machine](results/machine.json)|ARM QEMU、IA-32 V86 均依次输出 SUSPEND、EXIT、REUSE OK。两个镜像的 tt_state 各 140 B，无常用分配器符号，配方只用静态数组和栈|
|[regress](results/regress.json)|两端旧九线程抢占退出流程和批量 Gateway 九帧输入、回执通过。分别覆盖默认空回执和单步发布兼容路径|
|[audit](results/lcs.json)|复用 P10.11 展开与 IR 归属方法，增加 recycle。仅 tt-startup 命中。既有 Monitor、Actuator、批量 Gateway 在两端均未出现 checked.rs 和 workers.rs 对应的链接源行|

按 experiments/tools/n21/scope.py 的 metrics 对 .rs、.s 截去测试尾部。底座 993 → 1018 行，新增 25 行安全接口与回执调用，unsafe 计数 43、汇编计数 12 不变。modules/src 与 composition/src 合计 2267 → 2514 行，函数 240 → 261，分支 112 → 126。硬件端口、汇编和链接脚本未改。对比 [P13 同口径审计](../p13/results/lcs.json)，既有六个应用镜像的装载大小、BSS、状态大小、可信 LCS 和总 LCS 均不变。新配方审计构建的 ARM Flash 为 5678 B、可信 LCS 90/199，IA-32 PT_LOAD 文件字节为 9039 B、可信 LCS 88/200。新配方包含验收断言，不能用整个镜像大小代替机制增量。

结论限于选中配方。实验支持将身份、提交权和最后访问检查迁移到这两个场景。尚未证明相对集中式或手写局部协议的复验成本优势，也不能从未选中时的裁剪结果推导启用后的时间成本。
