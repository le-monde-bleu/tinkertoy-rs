# Rust 原生组装安全不变量台账

[方案](N1-N8.md) · [追踪](TRACKING.md) · [R36 台账](../route-a/INVARIANTS.md) · [20 项操作及来源](../../results/native/n1/contracts.csv) · [18 个契约计划](../../results/native/n1/decisions.json)

## N1　声明边界

单核、有限槽位、约定协议的串行端点。移植层、真实硬件停写、异常处理栈、控制器和组装期证据输入仍须信任。未引入 R46 的可信底座或栈预算准入。Miri 关注可解释的 Rust 路径，不能验证设备、汇编、中断时序及主机 Python。N1 复核 R36 存量证据并重跑指定配置，尚未对任何新 Rust 组装器授权。

- **S1 实例及归属**。只有对应实例和当前主体持有的有效权限才能改变权威状态。Rust 类型相同不代表运行时实例相同。
- **S2 释放时序**。撤回等待、停写、归还、回收分别确认。控制流必须离开已退休帧并完成最后访问，才允许释放和复用。
- **S3 提交及回滚**。拒绝不得确认成功或丢失待提交结果。允许明确隔离并损失容量，不承诺活性、公平性或无条件可恢复。

### 权威状态、拒绝后条件与迁移义务

下表覆盖 11 个异步操作、4 个就绪操作、5 个栈操作。逐操作的 S 编号、依赖集合、原始契约文件与摘要见 contracts.csv。来源依赖变化时重新检查受影响操作及交接边。无法证明依赖图完整时执行全量复核。

| 操作 | 边界和执行位置 | 必须验证的拒绝或提交结果 | 复核阶段 |
|---|---|---|---|
| issue / write | issuer 绑定域、槽位和代次，producer 持写权 | 错误域、旧代次不改变当前请求 | N5 |
| cancel / stop / give | waiter 取消等待，producer 确认停写并归还 | 未停写不得复用，错域归还保留原权利 | N5 |
| fifo / notice / ready | transport 传递顺序，channel 核对通知和真实状态 | 旧通知不唤醒新等待，不能只凭消息交还权限 | N5 |
| pool / commit / ack | storage 保持结果，consumer 比对，Edge 决定确认 | 暂存拒绝可重试，错值不得确认，成功只消费一次 | N5 |
| admit / choose | Multi 为资格和次序的权威来源，后端存储提供候选 | 非法候选不得执行，已接收任务保持可追踪 | N4 |
| withdraw / rotate | Multi 在变化后维护逻辑顺序 | 撤回后不得继续选中，错误顺序按保护路径处理 | N4 |
| reserve / publish | CheckedBook 验区间，Tasks 仅发布完成初始化的实例 | 活动区间不重叠，失败不发布半初始化实例 | N4 |
| save / retire / reclaim | port 保存帧，controller 移除活动引用，CheckedBook 控制释放 | SP 不合法不得发布，最后回复及离栈前不得回收，重复释放拒绝 | N4 |

### 八条端到端规则

[R32 原实验](../paper/R32.md)提供历史用例。下列是迁移必须保留的断言。N1 的默认镜像交互不替代全部故障注入。

| 编号 | 需要保持的语义 |
|---|---|
| E1 | 事件域彼此独立，嵌套活动时禁止注销和稳定重绑，排空后可重绑 |
| E2 | 重建任务后迟到完成不唤醒新请求，正确值只交付一次 |
| E3 | 同任务取消再等待，旧队首通知不结束新等待 |
| E4 | 拒收后可重取原结果，成功后不可重复消费 |
| E5 | 温区相同仍核对原值，错误字节不确认 |
| E6 | 取消不等于停写，停写不等于归还 |
| E7 | 同代次的不同通道拒绝错还，凭证能交回原域 |
| E8 | 空闲提议、重复排队与队满失败不能制造虚假活动，排空后可编辑 |

### N1 实测与 N6 裁剪门槛

1. SDK 默认构建调用 plan。Sampler 和 Edge 开启 contracts Cargo feature，但没有 --contracts 就不执行资源证据判定。Pipeline、Monitor、Actuator、Gateway、Thermal 两端共十次申请 full 均被拒绝，不能把普通启动算成该契约通过。
2. 三角色在两个目标各执行 full、auto 和 manual。Lifecycle 的 manual 选 both，另两者选 none，指的是 Ready / Book，两者之外的协议检查仍然有效。Sampler 保留 wire、对端前提和 commit。Edge 另保留 loan、alarm。两端每模式分别复核 Sampler 43 帧、Edge 116 轮交互及 Lifecycle 六轮 SCT*W 后 PASS。
3. 默认 Lifecycle 的 lazy、free_list、terminate 在 auto 下满足旧证据，省略 Ready 和 Book。full 和 manual 均保留二者。frame 与 retire 始终保留。ARM full 相对 auto 增加 584 B Flash、104 B 非栈静态 RAM、360 B 内核栈水位，最大单任务水位不变。IA-32 文件量增加 1404 B，内存映像增加 1520 B。仅此配置，不能推广到所有组合。
4. [旧策略矩阵](../../results/paper/r34/selection.csv)与[诊断](../../results/paper/r34/diagnostics.csv)在本轮重新执行。证据冲突、未知来源、环、手工漏选必要保护和不匹配的提供者必须按旧判定拒绝。撤回历史可以恢复保护，来源失配不得直接视为通过。新旧证据必须分开保存。
5. N6 必须实际绑定类型、依赖与保护器，复验变更、漏边和缓存失效。Tagged 需要清洁会话，OneShot 需要每次 issue 唯一终止响应，Draining 需要生产者停写后的有序屏障。声明不能保证外部设备守约。若可信路径、协议或资源假设变化，重新审计并用 full 对照，不能仅复用 R36 文件摘要。

## N2　默认 Pipeline 的兼容边界

[组装定义](../../systems/pipeline/src/system.rs) · [交互与段记录](../../results/native/n2/images.json) · [隔离输入](../../results/native/n2/isolation.json)

本角色没有 R34 契约配置。N2 未移植 auto、manual 或 full 判定，未签发省略检查的证据。保留原应用、底层状态所有者、硬件端口及检查。Rust 主机构建脚本属于新增受信的目标配置代码，不能为资源行为背书。

| 责任 | 本轮核对 | 不能推断及失效条件 |
|---|---|---|
| S1 实例及归属 | Sparse、Circular<Job,2>、Bitmap<2> 与 Fixed<Scan> 由编译器在真实 run 入口实例化。仍由 Inbox 绑定和移除 Id(1)，检查接收的 handler。 | 不能由类型匹配推出 FIFO 行为或同域。替换队列、池、标识或控制器都要重验。 |
| S2 释放时序 | 每项样本保留 start、write、stop、release、signal 的成功路径及断言。板级调用仍经原端口。 | 这是有界软件端点。未验证迟到写、并发 DMA、任务退出、栈回收或未知中断组合。 |
| S3 提交及回滚 | 原应用断言通知排队、分派和移除成功。两目标均返回 2a，ARM 启动帧一致。 | 合计相同不能单独证明顺序或失败回滚，负向行为留给 N3–N6。 |
| 入口与依赖 | 从无 SDK 的副本直接链接，缺失 IA-32 配置被拒绝，复核向量、Multiboot 与实际启动。 | 仍信任本地构建环境、共享回调、机器代码和链接脚本。构建参数检查不防任意宿主篡改。修改目标、链接配置和共享文件需复验。 |

四个无 Python 构建与模拟器运行分开。没有新增目标 unsafe 代码。没有将跨构件契约的存量历史结果扩展为对新应用或所有组合的证明。

## N3　类型可接入与行为责任

[验收报告](N3.md) · [隔离与诊断](../../results/native/n3/isolation.json) · [主机检查](../../results/native/n3/miri.json) · [适配层](../../systems/common/)

| 责任 | 本轮执行点及证据 | 尚需信任及复验 |
|---|---|---|
| S1 实例及归属 | Pipeline 要求 Queue<Job>，Pair<u8> 被拒绝。事件状态只绑定选定 App 和 Domain，缺 notify 无法编译。单应用隔离树可启动。 | 类型相同仍可能实例不同。应用、表、状态所有者与处理函数映射发生变化时重验。角色 cfg 及目标配置属于受信构建输入。 |
| S2 释放时序 | 继续执行原 Pipeline 软件端点的 start → write → stop → release → signal。ARM 完成路径先交还异常帧借用再构造同级帧。两端交互通过。 | 新适配层没有新增 unsafe 块，仍信任板级机器代码、帧布局、链接脚本与适配层的地址和顺序约束。Miri 不覆盖裸机。没有给任意池或异步设备签发释放证据。 |
| S3 提交及回滚 | Pair 单测和 Miri 检验满时拒绝不覆盖、交错出入队 FIFO 和空队列。事件 full / replace / fixed 根据应用选择，冲突配置被拒绝。 | Queue 签名只规定输入和返回类型。错误排序、错误返回值、同类型跨域、任意失败路径仍需单独验证。2a 和成功交互不能证明全部行为。 |
| 裁剪与替换 | 旧 ARM 控制仍见 reader，专用 Pipeline 不再需要其他应用。下游隔离时删除内置 FIFO 依赖，所有保留输入哈希不变。 | 仅对 N3 三个角色的静态配方成立。符号缺失可能来自内联。未授权自动省略任何契约检查，不能推广到旧 SDK 或未登记构件。 |
