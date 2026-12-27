# 开放组装安全不变量台账

[原台账](../native/INVARIANTS.md) · [20 项操作基线](../../results/native/n8/contract-map.csv) · [N9](N9.md) · [N10](N10.md) · [追踪](TRACKING.md)

## N9　冻结与增量核验

N8 保证只适用于原实现及其约束范围。N9 的外部包沿用 Field 的 full 暂存检查，未获得 Lifecycle 的省略资格。下表将历史义务与本次新增证据分开。未覆盖项继续跟踪，不因重命名自动成立。

|不变量与操作|维护位置和失败行为|N9 证据与后续责任|
|---|---|---|
|S1 实例及归属。issue、write、give、notice、ready、pool、ack 等|[RequestDomain](../../src/contracts/request.rs) 校验通知；[原型](../../tools/n9/reservoir/logic/src/lib.rs) 中不同实例不能交付对方结果。连接方向用 Link 类型限制。|wrong_instance、双端启动、swap 编译拒绝。方向类型不能区分同型实例。N13 需要把实际待交付实例和凭证绑定。|
|S2 释放时序。write、cancel、stop、give、ready|[暂存窗口](../../systems/field/stage.rs) 取走池槽后才调用 evaluate。本轮确认仅作用于值，未持有原缓冲区。|没有验证跨确认的缓冲区保留或真实 DMA 停写。N13 增加取消、迟到、停写、归还和恢复的闭环。|
|S3 提交及回滚。fifo、notice、pool、commit、ack|本地 Confirm 对错误服务号或不匹配值返回 false，待确认值保留；成功消费一次，重复拒绝。|reject_retry_duplicate、threshold。使用简化值匹配，未覆盖相同值跨代重用。N13 验证代际和失败重试。|
|S1–S3 就绪队列。admit、choose、withdraw、rotate|保留 N8 调度器与控制器责任。重复、失效候选和撤回失败不能导致错误提交。|本次未重跑调度矩阵。N11、N13 必须验证独立策略与存储组合。|
|S1–S3 任务栈。reserve、publish、save、retire、reclaim|可信端口完成保存与最后访问后才可复用，不能提前回收。|单任务启动及水位记录不证明回收顺序。N10 保留端口边界，N13 重验。|
|连接、证据和裁剪|[共用声明](../../tools/n9/reservoir/logic/link.rs)与[宿主计算](../../tools/n9/reservoir/logic/build.rs)记录有向端点和目标。目标常量校验不一致拒绝；原导出脚本拒绝未经审核的省略。|drift、prune 两端拒绝。descriptor_does_not_prove_execution 证明描述相同仍可走不同业务流程。N14 只能在受控操作和证据均匹配的范围内授权。|

## 信任假设

原有机器端口、编译器、构建脚本及审核者仍受信。外部业务 crate 禁止 unsafe，未限制任意宿主构建脚本。Miri 只覆盖主机测试路径。输出 A1 不能证明任意程序都执行确认；需在受控提交处验证不可伪造且一次消费的授权。未知关系不允许以旧证据裁剪。无保护可用时拒绝接入，不能将“不适用”登记为“通过”。

## N10　开放启动的责任边界

[双端实验](../../results/open-assembly/n10/external.json) · [编译拒绝](../../results/open-assembly/n10/rejects.json) · [边界拒绝](../../results/open-assembly/n10/boundary.json) · [兼容证据](../../results/open-assembly/n10/n6/observed.tsv)

|义务与责任方|实施与验证|未覆盖或禁止推论|
|---|---|---|
|目标、唯一入口与异常边界。link.rs、entry.rs 和机器端口|目标及参数匹配后选择链接脚本，链接与启动不按业务名判定。缺脚本、缺接口、错误参数、非支持目标、重复类型和重复 start 均拒绝。两个平台真实执行异常返回。|信任工具链、清单、板级参数、链接脚本和机器码。forbid 约束示例库，没有对任意下游构建脚本强制沙箱。|
|设备所有权与中断串行。port::Device、State 和 machine|私有 Device 仅在主任务启动时构造。主任务消费事件，工作任务仅获让出函数。设备移动后再用触发 E0382。IRQ 不调用业务，定时事件合并，RX 满时报告 Overrun 并丢弃待取字节。双端观察时钟和两次下降沿。|依赖现有单核机器端的中断串行化。无任意设备独占证明。没有用确定性突发流验证 Overrun，不保证无丢包、公平或实时性。|
|S1 常驻任务与上下文。State::control、Mapper::route、app::State::service|只创建一或两份常驻栈，帧来自端口初始化或当前异常。双任务让出后只切换到另一栈，恢复前检查所选帧边界，业务不提供裸 SP。三轮工作任务计数后才能输出 73。|不向任意调度策略转移该结论。无分配和回收操作，活动栈回收不在该实验中。帧范围检查不能证明越界写前保护。|
|S2、S3 异步资源与提交。原受检系统及检查器|旧指纹拒绝后以 full 重新观测。8 项镜像、轨迹与当前授权文件对应，N6 决策、失效检查和 N9 裁剪拒绝重跑。开放入口只交付字节值，配对对照保留 full 暂存检查。|无设备异步借用、代际确认、停写证明或自动裁剪接口。禁止将旧端点证据外推到新应用。N13、N14 继续验证。|
|新增可信代码审查。端口与适配层维护者|新增 Rust 调用既有 frame、service、output、reply、read_byte 和 require。通用层不解引用裸指针，单字节发送依赖同步完成及原栈窗口检查。IRQ、帧检查和服务号解释仍需信任。unsafe 词行 50、汇编宏 16、独立汇编 270 行不变。|可信逻辑增加，不能由 unsafe 计数相同推出 TCB 大小不变。Miri 只覆盖可在宿主执行的路径。|

## N11　外部构件与逻辑调度提交

[设计与实测](N11.md) · [实现](../../components/composition/src/lib.rs) · [主机与 Miri](../../results/open-assembly/n11/tests.json) · [ARM 编译拒绝](../../results/open-assembly/n11/arm-rejects.json) · [IA-32 编译拒绝](../../results/open-assembly/n11/ia32-rejects.json)

|范围与责任|实施与证据|边界|
|---|---|---|
|S1 创建候选。Admit、Multi、Controller|Local 只收到一次性 View。拒绝、无效 ID 或不满足更高等级条件的提名不提交。由框架决定 Keep / Higher，发布失败退还预留。rejected_candidate_returns_stack 反复拒绝后仍可填满容量。|等级来自框架状态，不依赖下游可写镜像。回调自身的外部副作用不回滚。|
|S1 就绪成员。Checked 与 Multi|独立成员表记录 ID 的有效等级。push 要求尚未入队，remove 要求匹配，top 不信任后端报告的等级。空队列须与登记一致。duplicate_wake_and_invalid_id 和 vacant_queue_candidate_stops 验证重复、无效候选与失败停机。|普通请求拒绝与后端违约不同。后端谎报时终止，不能保证恶意后端的可用性、公平或顺序。当前检查按槽位，不证明跨代旧通知安全。|
|S1 任务和逻辑栈。Lifecycle 与 Controller|初始化失败不发布。先撤销调度资格，再执行属性终结，最后释放预留。rejected_initializer_and_recycling、replace_worker 检查容量耗尽、多轮回收和重复退出。外部无法直接写私有控制器。|依赖既有 Book 实现和回调正常返回。未证明任意 Book、硬件栈最后访问或栈越界保护。N11 没有将外部 ID 或地址直接作为物理恢复帧。|
|S1 路由。Routes 与 Assembler|缺少必用 Wake 或 Tick 编译失败，compact 允许删除计时路径，错误 Fits 被拒绝。真实计时、阻塞唤醒、空闲和退出在串口轨迹复核。|开放创建决策和 Rules 钩子，其余受控转换选择标准处理器。编译器检查连接，运行检查处理候选，均不保证处理器功能正确。|
|S2、S3 通道与提交。原 Inbox、Sampler 及提供者|Queue 拒绝后退还槽位，绑定未被错误占用。queue_rejection_refunds_pool 与 bounded_inbox_retains_accepted_jobs 验证拒绝、容量、待处理解绑和顺序。Pipeline 保留 OneShot 的停止、归还与分派顺序。|仍须信任所选 Pool、Queue、Bindings、Tasks 的语义。没有向新图提供自动省略授权，不把测试扩展为真实异步设备停写保证。|
|可信范围|新增 tt-compose 使用 no_std 和 forbid(unsafe_code)，不改原移植层。Checked、Admit 和生命周期适配需要纳入相关行为不变量的审查。|未增加 unsafe 和汇编，不等于行为可信代码量不变。Miri 不运行中断、汇编或模拟器。|

**兼容证据**　[历史与原生复核](../../results/open-assembly/n11/regression/) 对比原 68 项 Miri 身份，8 份 full 观测的授权指纹仍与 N10 相同。原有义务没有因 N11 开放新构件而被视作自动满足。N4 路径变化触发严格尺寸断言，固定路径后对比原 ELF 摘要通过。不得用只匹配执行轨迹的镜像替代有身份绑定的证据。

## N12　服务调用、任务选择与物理帧

[设计与资源](N12.md) · [路由](../../components/dispatch/src/lib.rs) · [端口](../../assembly/port.rs) · [测试](../../examples/n12/level/application/src/tests.rs) · [归档](../../results/open-assembly/n12/)

|性质与责任主体|强制位置与失败行为|验证与边界|
|---|---|---|
|S1 来源与权限，System / validate|静态检查保留号、唯一性、位图、对端和启用中断的绑定。工作任务的 Services 不含输入输出。未注册、错误调用者在进入 Mapper 前返回 DENIED。|每端 11 个编译拒绝，启动后用真实陷入验证未知号和越权。授权的服务本身仍须遵守业务语义。|
|S1 调度候选，Router::dispatch|仅主任务初始就绪。拒绝重复唤醒及挂起最后一个任务。dispatch_with 完成注入后再检查越界、未就绪及 Local 越权。拒绝时不提交新就绪位图，不切栈。|permissions、post_hook_gate、roundtrip 及机器非法目标用例。只约束调用的目标与位图，不回滚 Mapper 或 Injector 内部的任意副作用。可失败的业务操作需自行暂存至提交。|
|帧归属与返回槽，State::route_value 及原平台代码|下游无法提交 SP。切换时由端口索引私有帧表，按任务栈范围检查恢复帧，检查失败停机。返回值写入调用者帧。|ARM 轨迹复核异常与 PSP，IA-32 核对 INT 255 保存帧，应用检查跨次恢复的标记。依赖单核串行入口、正确的保存恢复汇编和足够栈容量。帧检查不提供越界写前保护。|
|S2、S3 请求与回收，水位示例及既有契约实现|只传值，单个在途样本，确认后取走结果。永久物理栈没有回收操作。旧通道与生命周期契约保持原保护。|两端各 258 次应答覆盖序号回绕。未证明任意延迟或重放请求可安全复用序号。旧证据不授权新图省略保护。异步所有权、拒绝原子性和最后访问后回收进入 N13。|
|可信范围|tt-dispatch 库与下游使用 no_std、forbid(unsafe_code)。二进制适配、端口、原机器层及构建过程仍需信任。|Miri 运行主机可执行的路由和策略代码，机器路径由模拟器验证。没有新增 unsafe 或汇编。开放回调必须可在中断中执行、有界、无阻塞且不重入。未保证任意策略可用性、公平性或实时性。|

## N12 补充　永久任务裁剪

[实验](N12-OPT.md) · [投影视图](../../components/dispatch/src/lib.rs) · [物理栈入口](../../assembly/port.rs) · [端口专项测试](../../components/dispatch/tests/permanent.rs) · [水位测试](../../examples/n12/level/application/src/tests.rs)

|性质及承担者|机制及失败行为|证据与适用条件|
|---|---|---|
|S1 就绪状态唯一性，Router|永久模式仅由 Router 持有就绪位图。Context::peer 只读本次操作预计提交的就绪位，不给予切换权限。Mapper 和 Injector 的候选仍须通过 Local、范围、就绪及返回槽检查。拒绝不提交位图和栈。|projected_ready_matrix 覆盖三种非空位图、两种调用者、四种行为及三种候选，共 72 组，逐操作检查两个就绪位。projected_peer 验证失败唤醒不泄漏状态。sparse_namespace 检查整个 u8 号域。未承诺钩子私有状态回滚。|
|S1 调度顺序，下游 Map 与端口|即时提交只在唤醒后选择工作任务；协作等待 Yield，定时只允许采样任务因 Tick 切出。工作任务的确认执行 Park，恢复尚就绪的采样任务。|interrupt_order、roundtrip、post_hook_gate 和两端真实陷入。ARM 双栈每六个样本验证十二次切换的原因。IA-32 在输出时核对保存帧。只适用于固定任务关系，动态优先级仍需显式选通用实现。|
|S3 物理栈存续，ARM 共享端口|链接器保留 COUNT × 1040 字节，COUNT 限于 1 或 2。第 i 槽使用半开区间 [起点 + 1040i + 16, 起点 + 1040(i+1))。每次只给原编号恢复帧，范围和对齐检查保留，失败停机。没有动态释放接口。|permanent_stack_windows 对比原 Heap 授予偏移、逐字节枚举 SP、检查跨界及地址溢出。实测重放核对栈窗口、帧序和栈区大小。依赖固定栈长、单核及启动一次。不能将直接计算地址用于可回收栈，不能推出栈越界写前保护。|
|S2、S3 消息和所有权，水位应用|共享采样值、序号、确认匹配和结果取走检查。统计关闭时仅删除计数相关字段。永久模式没有逻辑栈回收义务，未更改旧系统释放和异步停写规则。|串口逐字节对照，两个平台各通过 258 个样本。迟到 DMA、跨域转交及动态回收没有新增证明。原有证据不迁移为省略授权。|
|可信边界|未修改平台汇编、原移植文件或旧通用分配算法。端口静态布局、投影和候选验证仍需审查。|主机和 Miri 单独覆盖纯 Rust 逻辑，QEMU/v86 覆盖机器路径。按需裁剪不意味着所有上层策略的功能正确或完整内存安全 TCB 已成立。|

## N13　开放入口的完整保护

[20 项操作索引](../../results/open-assembly/n13/contract-map.csv) · [资源实现](../../components/protection/src/lib.rs) · [正反例](../../components/protection/tests/contracts.rs) · [分层验证](N13.md)

|义务及责任主体|保护条件与失败规则|证据和限制|
|---|---|---|
|S1 请求实例，Delivery|构造时独占两条缓冲，签发私有域与不回绕序号。异域、过期和重复操作不改变当前请求。|issue_owner、timeout_late、serial_never_wraps，构造和别名编译拒绝。序号耗尽关闭签发，域依赖底层启动身份。|
|S2 停写归还，WithQueue 与 Channel|取消仅撤回兴趣。未停写不能归还，未归还不能复用。异域归还保留原借用。|producer_order、timeout_late、fifo_loan、机器 probe。设备如实停写为前提，未验证真实 DMA。|
|S1、S3 提交与确认，Delivery 与 Map|容量检查先于钩子和消费。满槽或拒绝保留原样本。仅匹配请求、样本、目标才确认一次。错误服务确认留在工作任务。|ack_backpressure、retry_after_bad_reply、两端 probe 和回绕。收据可复制，外部副作用由钩子负责。|
|S1–S3 就绪与任务，Domain、Multi、CheckedReady|私有任务实例防止旧槽访问。权威账本维持优先级和 FIFO，异常实现隔离，机器路由与逻辑调度不一致则停机。|ready_isolation、registration_rollback、frame_last_use、managed。未保证公平性、调度时限或任意抢占交错。|
|S1–S3 栈，Domain、CheckedBook、端口|逻辑栈范围、对齐和重叠检查。初始化失败不发布，归还失败隔离。只回收已阻塞且丢弃恢复权的实例，最后借用未结束时编译拒绝。|frame_last_use、book_quarantine、failed_reclaim_closes_admission、E0502。逻辑帧与永久物理栈分开，端口继续负责真实帧保存和恢复。|

保护覆盖通过这些入口进行的资源操作。底层构件、入口、实例关系、设备协议或工具链改变时需要重新审查并运行关联用例。旧的免检证据和本轮实验通过记录均不能直接用于 N14 裁剪。

## N14　受审核就绪队列的条件省略

[绑定入口](../../host/contract-check/open.rs) · [审查记录](../../host/contract-check/review) · [规则](../../host/contract-check/src/policy.rs) · [复现实验](N14.md)

|义务与责任主体|执行点、前提和失效动作|核验与剩余风险|
|---|---|---|
|S1、S3 启动实例与绑定，检查器和审核者|同一声明定义 boot/0、Linked<2,4>、构造类型。限定单核、序列化、全新空队列和固定调度器。普通域构造始终包装 CheckedReady。受审入口的 Machine::create 私有，初始化时创建空队列，调用者不能注入已有链接。|两端审核记录、生成构造器与真实下游构建。boot/0 是固定拓扑的审核标识，动态任务身份继续使用 Ticket。不能从标签推断任意程序的真实实例。|
|S1–S3 admit、choose、withdraw、rotate，控制器和具体队列|所有调用遵守槽、优先级、成员资格和同级 FIFO 的先决条件。检查器只在源码、端口、目标、工具链及审查记录匹配时授权省略 ready。只有这一分支将已审查 Linked 的顺序正确性纳入可信假设。|linked_fifo 在主机与 Miri 各遍历 256 组，比较独立排序、权威账本和实际队列。两个端口抽查路由目标和真实恢复。省略后没有队列偏差隔离能力，错误审核可能破坏顺序，有限测试无法证明所有交错。|
|S3 失效与选择，Cargo 和宿主检查器|默认 full，auto 无证据回退，manual 省略无证据拒绝。构建前重新读取输入。目标、连接、实例、容量、同名实现、锁、源文件集合或证据任一变化均触发重新审核。|[ARM](../../results/open-assembly/n14/arm-drift.json) 和 [IA-32](../../results/open-assembly/n14/ia32-drift.json) 各 11 类变化及热缓存恢复。依赖批准表完整性、可信编译器和 Cargo 缓存，不防恶意构建脚本或伪造审批。|
|S1–S3 未授权义务，资源所有者和硬件端口|CheckedBook、注册回滚、帧检查、最后访问、代际、停写、归还、待确认单槽及提交匹配全部保留。旧授权不跨域。|N13 全矩阵重跑。物理栈永久保留、单核和软件模拟停写的边界不变。自动裁剪不提供额外内存安全证明。|

## N15　示例迁移与新消费者

[验收记录](N15.md) · [回归清单](../../results/open-assembly/n15/regression/jobs.json) · [ARM 轨迹](../../results/open-assembly/n15/activity.json)

|义务与责任方|约束与失败行为|证据和边界|
|---|---|---|
|S1–S3 构建输入，消费者、Cargo 和审核者|旧角色 feature 限于兼容入口。新连接不携带旧实例的裁剪授权。编译器拒绝缺失 DMA 接口、没有同伴的切换、事件与确认冲突。|[包清单](../../results/open-assembly/n15/external-arm/package.json)、[拒绝](../../results/open-assembly/n15/external-ia32/negative.json)、[迁移](../../results/open-assembly/n15/coverage.csv)。文件只读与摘要复核依赖可信宿主。|
|S1 路由，Router 与下游 Mapper|只有采样者可提交和读取确认，工作者才能取单及完成。拒绝未注册服务、错误调用方和不匹配的完成，不推进已提交状态。当前单槽忙时不覆盖。|[路由与测试](../../examples/n15/downstream/application/src/lib.rs)、[Miri](../../results/open-assembly/n15/regression/miri-direct.json)。路由器约束目标和权限，下游仍负责在拒绝前避免不可逆副作用。|
|S2 停写与归还，Delivery 和通道所有者|取消不等于停写。未停写不归还，重复归还无效，迟到写入和通知不能污染新实例。确认前保持唯一 pending，错确认和重复确认失败，拒收后允许重试。|[确认版](../../results/open-assembly/n15/external-arm/held.json)、[双替换](../../results/open-assembly/n15/external-ia32/held-queue-pool.json)。启动探针与软件停写，非硬件 DMA 证明。|
|S1、S2 暂存和应用状态，外部池、队列与应用|暂存顺序为前值再现值，满时拒绝且保留已有样本。应用确认服务编号 44 校验请求序号、值和判定结果。直接交付不开放资源确认接口。|三种执行关系各四组暂存组合和统计版。两槽外部暂存与受保护传输分离，有限测试不保证任意外部实现满足 FIFO。|
|S3 证据隔离，审核者|重建候选与已批准的 ELF、记录分别保存。仅轨迹一致不能继承批准。|[重建候选](../../results/open-assembly/n15/regression/candidate.tsv)、[固定路径](../../results/open-assembly/n15/regression/fixed.json)。不扩展 N14 授权域。|
|S1–S3 机器状态，单核端口|应用仅经服务完成交接。ARM 单事件没有工作者切换，双任务每个合法样本一次往返。非法样本不推进。|[单事件](../../results/open-assembly/n15/external-arm/event.json)、[双任务](../../results/open-assembly/n15/external-arm/direct.json)。IA-32 只有观测帧与串口，缺少等价活动栈数据。填充水位不证明不存在栈溢出。|

## N16　独立重建与证据域复核

沿用 [N15](N15.md) 的责任边界。受测提交 552f2a6，无新增授权、unsafe 路径或批准项。以下记录对应 [隔离移交](../../results/open-assembly/n16/handoff.json)、[回归包](../../results/open-assembly/n16/regression.zip) 和 [只读复核](../../tools/n16/verify.py)。

|责任与前提|复验及结果|剩余风险|
|---|---|---|
|S1 服务与机器交接，应用、Router、单核端口|Station 入口经 TABLE 检查调用方与服务号。外部包重命名、双替换、单事件、双任务均对照帧。ARM 单事件只有初始任务，直接与确认交付各六次往返。拒绝路径由下游 Miri 和主机测试覆盖。|不保证第三方回调无副作用、公平或实时。IA-32 缺同等活动栈轨迹。|
|S2 异步归还，Delivery、资源所有者|启动探针核验未停写不归还、迟到写入、重试、错确认和重复确认。两个暂存提供者独立或联合替换不取得传输内部权限。确认版累计归还 9。|软件停写假设、单槽协议及有限序列。未覆盖硬件 DMA。|
|S3 检查省略，审核者和 host/contract-check/open.rs|仅授权目标的 boot/0 → fresh/Linked<2,4> 连接命中。双端热缓存变更复核回退和拒绝。Linux 与 Windows 的 [输入清单](../../results/open-assembly/n16/scope.json) 源码摘要相同，审核域不同。Linux 自动保留 ready，手写省略双端均拒绝。book、frame、retire、delivery 未因 ready 证据而省略。|编译器、宿主、审核流程和输入枚举可信。整域失效可能偏宽。禁止按输出或尺寸相同自行晋升证据。|
|实验交接，打包者、接收者|隔离前后源清单一致，接收端逐项校验 ELF，启动前后比对摘要，活动轨迹与源镜像绑定。历史候选与原批准记录分开。|摘要防止误用错版本，不能替代可信来源或证明硬件行为。|

复核范围和未达目标见 [N16](N16.md)。不从 Miri 成功、编译拒绝或有限执行推导任意代码的完整内存安全。

## N17 静态多任务

|性质及负责方|执行与验证|边界|
|---|---|---|
|任务身份及入口，System、Router|显式表 1–8 槽，0 号就绪并使用 start，其余均有入口。禁止混用 WORKER。检查服务、调用者掩码、目标及中断绑定。双端非法配置编译拒绝。|数组下标在镜像内固定。优先级不保证公平性。|
|S1 就绪与分派，Router、Mapper、Injector|仅唤醒休眠目标，禁止越界和自唤醒。Park 只清调用者，不允许空集。经钩子后再校验目标 ID、就绪性及动作，失败保留旧就绪集合。双任务投影限定在两槽。站点逐轮检查顺序、回报和栈标记，外部案例验证时钟路径。|单核串行分派，回调私有状态不回滚。未验证任意回调终止或实时性。|
|栈与恢复，两平台端口|静态独占各区间，校验尺寸、对齐和板级容量。按实际所属槽约束保存帧和参数窗口，恢复前复核目标。永久任务挂起不释放栈。ARM 检查 SP 轨迹，IA-32 检查运行结果。|信任链接、异常入口、汇编和中断串行化。窗口检查不提供任意栈溢出的写前保护。任务栈需独立估算。|
|S2 资源与异步归还，原所有者及 Delivery|保留 book、frame、retire、delivery 检查，复跑未停写归还、迟到写、确认、重试、回绕及保护替换。任务唤醒不转移缓冲区所有权。|永久任务路径不执行动态栈回收。已有协议和软件停写假设不扩展到任意设备。|
|S3 证据，contract-check 与审核者|平台变动先使旧证据失效。全保护复核八条 Lifecycle 轨迹，另复核双端 boot/0:Multi→fresh/Linked<2,4>:fifo:rr:v1 的输出、切换及目标帧信息，仅后者的批准范围允许省略 ready。热缓存漂移和非法配置复测。|新任务图不继承审核。摘要绑定输入，不证明任意策略正确。|

见[实验和限制](N17.md)、[复核材料](../../results/open-assembly/n17/review/)及[新任务测试](../../examples/n17/station/application/tests/static.rs)。

## N18 静态任务容量

下表覆盖 tt_dispatch 静态任务表和两个 32 位端口。S1 为就绪与分派，S2 为资源生命周期，S3 为检查省略授权。N17 的八槽范围保留为历史结论。

|性质及责任方|执行与复核|边界|
|---|---|---|
|容量和身份，入口及 Router|count 由表长推导。B = bytes(count)，要求精确匹配。所有外部 ID 在索引前校验，字节与位分别取商和余数。启动时只置有效位，唤醒和挂起只翻转有效位，故尾字节闲位保持零。九任务配一字节的负例在编译期拒绝。|单核、永久任务。任务 ID 为 usize，服务参数在这两个目标上均为 32 位。|
|操作权限，Binding 和 Callers|Mask 只覆盖 0–7。Tasks 为编译期检查过的严格升序 ID 列表。All 覆盖整张表。中断不得只覆盖低八位。WakeIn 的半开区间必须非空、有界、与授权调用者集合不相交，运行时再次检查传入 ID 和休眠状态。|应用指定授权关系，框架不能判断应用是否授予过宽。服务 16 以上的编号空间仍由 ABI 决定。|
|S1，Router 和移植层|初始主任务就绪。Wake 只加休眠任务，Park 只移除调用者且跨全部字节检查非空。Mapper、Injector 之后复核选择和 Local 限制。失败不提交候选集合。原有效任务不因其他字节写入而消失。Host/Miri 用独立集合核对 257 槽，实机指令模拟验证跨字节唤醒和时钟切换。|Mapper 的自有状态不回滚。保证限于分派器接收的操作，不保证公平性、响应时间或应用一定返回。|
|栈与帧，assembly/port 和两平台 machine|尺寸校验及常量前缀和保证槽端点严格递增，二分找第一个大于偏移的端点。槽号及帧窗口仍经原路径复核。17 任务在 ARM 链接期触发 MSP 预留检查，在 IA-32 正常运行。|信任启动布局、中断串行化和恢复汇编。栈区能放下不代表最坏栈深安全。无通用写前保护。|
|S2，资源所有者与 Delivery|任务选择不授予异步写权限。book、frame、retire、delivery 检查仍独立，保留暂停、迟到、错确认、重试及回绕的回归用例。|静态任务挂起不归还栈。未扩展到硬件 DMA 或动态退出。|
|S3，构建检查器与审核者|分派与端口输入变化后先全保护运行，核对双端历史、ARM 切换、IA-32 槽和返回值，更新两个 open.tsv 记录。仍只有原指定目标与连接可按证据省略 ready。未把授权外推到新任务图。独立 Lifecycle 审核域保持不变。|摘要用于绑定审核范围，无法替代人工判断或证明任意组合。|

详见[设计与开销](N18.md)、[高编号测试](../../examples/n18/station/application/tests/capacity.rs)、[两端复核材料](../../results/open-assembly/n18/review/)及[边界检查](../../results/open-assembly/n18/limits.json)。

## N19 通用分派优化

N18 的任务域、就绪集合、栈与帧、异步写权限和证据审核边界保持有效。新增义务集中在编译期表示转换和位图访问。

|义务|保持机制及证据|边界|
|---|---|---|
|权限与动作等价|Router::boot 先验证原表。L 不符、空表、超过八任务或含 WakeIn 时走通用查找。紧凑路径按原顺序保留请求、动作和唤醒目标。对已验证调用者，All=0xff、原 Mask、升序 Tasks 的按位并集均与原谓词等价，未用高位无合法调用者。显式列表全部单成员才用相等比较，其他保留二分查找。|L 只提示表示方式，不授予权限。应用仍决定原始权限。|
|S1 位图和提交|B=1 时，caller 和 Mapper/Injector 返回值先检查任务域再移位，固定唤醒目标由表验证，WakeIn 另查范围。挂起和唤醒只改变局部候选，禁止重复唤醒及空就绪集合，最终复核就绪性与 Local 限制后才提交。未修改平台帧恢复。|差分测试共享 Ready 和提交实现，用显式拒绝断言及 N18 独立集合测试补充。Mapper 自有副作用无回滚保证。|
|零堆与容量|行在编译期形成，Router 未增加实例字段，位图仍为 ceil(N/8) 字节。29 份 ELF 的[符号记录](../../results/open-assembly/n19/symbols.json)按镜像摘要绑定，检查标准分配入口。九任务及以上继续走通用表，IA-32 跑到 257 任务。|约束针对本次静态分派路径和所测镜像。符号扫描无法证明任意外部实现不分配。|
|S2 资源生命周期|压缩的只是动作查找。未变更任务栈所有权、最后访问、异步写入权、Delivery 或序号耗尽处理。保留全保护、回绕、非法引用和耗尽测试。|静态永久任务，无硬件 DMA 验证，无栈溢出写前保护。|
|S3 证据作用域|两端先用空批准表全保护运行，比较 N18 的历史、绑定、ARM 切换及 IA-32 槽和返回值，检查摘要再更新两张回执。只对原连接、目标和输入匹配的 auto/manual 省略 ready。每端 11 种变更均须自动保留、手写省略失败、恢复后重新匹配。另查热缓存和三种非法参数。|不批准新任务图。Lifecycle 的八项原始授权保持独立，新构建记录只作观测。|

[实现与限制](N19.md) · [差分测试](../../examples/n19/routes.rs) · [证据](../../results/open-assembly/n19/review/)

## N20 独立轻量级可信底座

|不变量或边界|维护机制和可核查证据|信任假设与限制|
|---|---|---|
|单向源码依赖|tt-startup 零 Cargo 依赖。只带 11 个底座输入独立编译，最终镜像以 install! 指定 Policy<N>。两端两种策略可运行，私有字段、直接 unsafe 和反向引用负例按预期拒绝。[隔离记录](../../results/open-assembly/n20/isolation.json)|约束编译单元。宏展开的 ABI 桥、静态存储、硬件代码和汇编仍需信任。上层 forbid 不能证明宏健全。历史角色入口不在此次分层范围。|
|S1 分派与现场|机器解码前检查当前栈窗口，对不同目标先验编号和保存帧再写回 current 与 saved。无效选择停机。策略拿到标量，不提供待恢复指针。原 Router 继续执行权限、就绪性、Local 和动作检查。[交接测试](../../assembly/src/lib.rs)及[站点记录](../../results/open-assembly/n20/station-comparison.json)|单核，复位一次，处理程序串行且不重入。机器检查与 Router 的逻辑提交是两层。任意直接 Policy 不自动获得 Router 的保证。错误停机不回滚用户策略副作用。|
|S2 栈与异步生命周期|非空静态任务集，单栈 512–65536 字节且 16 字节对齐。常量计算前缀，ARM 每栈另留 16 字节。栈区和帧表静态持有，任务永久存活。异步写权限、归还、迟到完成、代次耗尽仍走原契约与回归。|现场检查仅发生在交接，不能阻止此前已发生的越界写。没有引入动态栈回收。设备停写仍依赖原模型，无物理 DMA 证明。|
|零堆|静态 Arena、Machine 和数组，不建立堆注册表。29 份[ELF 符号](../../results/open-assembly/n20/symbols.json)绑定镜像摘要并查标准分配入口。|限定本轮静态路径和所测配置，不能推广到任意下游自行接入的分配器。|
|S3 证据有效范围|两端全保护重审原连接，核对原历史、切换或槽位与结果，更新两张[回执](../../host/contract-check/review/)。新增机器后端纳入摘要。改变后端后 auto 保留检查、manual 省略拒绝，恢复才重新匹配。[ARM](../../results/open-assembly/n20/bind20arm.json) · [IA-32](../../results/open-assembly/n20/bind20ia32.json)|不授权新策略、新任务图或新硬件。Lifecycle 原八项批准表未更新。|

[设计、测试与代价](N20.md)

## N21 统一机器底座与开放组装入口

|不变量或边界|机制与证据|限制|
|---|---|---|
|单向源码依赖|八工程使用禁止 unsafe 的公共 node.rs，消费方注入 Driver。tt-startup 无 Cargo 依赖，单独构建后再装入调用方。[隔离与拒绝](../../results/open-assembly/n21/isolation.json)|仍需信任 ABI 桥、汇编、寄存器访问与工具链。直接策略本身负责任务语义，未证明完整内存安全 TCB。|
|S1 分派、就绪与现场|当前帧解码前检查窗口，恢复目标由机器槽表选取。Enter 仅允许单任务域，按深度有界的 Parents 后进先出，Return 检查服务来源、父帧位置及窗口，连续处理复用原父帧。Router 保留权限和就绪检查。[静态任务](../../results/open-assembly/n21/station-comparison.json) 与 [交接代码](../../assembly/port.rs)|单核、中断串行、复位一次。直接 Policy 不自动获得 Router 的逻辑保证。窗口检查不能阻止发生在检查之前的栈越界写。|
|S2 任务实例与栈回收|Lifecycle 的 CheckedBook、CheckedReady 持有逻辑分配和就绪关系。Retire 选定其他目标后清除旧现场，不向旧帧写回。Discard 仅淘汰非当前、非下一目标的已保存工作槽。Restart 只接受空闲槽并重建初始帧。[测试](../../tools/n21/host/src/lib.rs) 与 [配方](../../results/open-assembly/n21/recipes-arm/)|策略负责逻辑静止点与实例结束。静态物理槽留存，未提供任意裸指针回收或动态堆替换。|
|S2 异步所有权与事件|Sampler 协议兼容检查，Edge 保留请求身份、取消、迟到完成及归还约束。Gateway 只读已完成的专属槽。Thermal 持有活动读数并最多暂存一个新读数，额外输入不覆盖已接收值。[交错测试](../../tools/n21/host/tests/thermal.rs) 与 [即时回包](../../results/open-assembly/n21/stress.json)|不保证无界突发无丢包、DMA 静止或任意设备时序。IRQ 时和后续服务测得 SP 相同只是一项指定负载的回归条件。|
|零堆|固定数组、静态 Arena、栈内有界消息与有界稀疏就绪队列。[应用测试](../../tools/n21/apps.py) 对每个可运行配置检查 ELF 分配器符号。|覆盖交付的固件配置，主机测试与工具不受限。历史 heap 标签不再表示真实堆实验。|
|S3 证据与失效|两个目标分别重审完整保护轨迹、历史、切换或槽位及返回值。仅匹配的具体 Ready 边可省略。变更底座文件时自动保留、手写省略失败、恢复后重新命中。[证据记录](../../results/open-assembly/n21/review/)|授权不跨目标、构件图或任意直接策略传播。未把旧 Lifecycle 证据用于新的直接入口。|

[完整验收与代价](N21.md)

## N22 模块级按需裁剪与验证

|边界|保持方式及核验|限制|
|---|---|---|
|单向依赖与零堆|策略常量选择编译路径，底座无应用注册表。信箱为定长数组，零容量不占空间。334 份应用与配方 ELF 检查分配器及平台入口。[回执](../../results/open-assembly/n22/symbols.json)|结合源码、链接与候选特性判断。主机探针的 syn 等依赖仅用于实验。符号缺失本身不能排除自定义分配算法。|
|S1 中断和分派|PIC 在静态现场准备前保持屏蔽。RX/TIMER 参与硬件启用及向量解码，关闭 RX 时直接策略的 read 返回 None。直接策略无信箱，常规路径保持溢出优先、节拍合并。Inbox 的四种容量与读出顺序并入底座 geometry 测试。保留当前及待恢复帧的窗口检查和服务参数验证。[隔离测试](../../results/open-assembly/n22/isolation.json)|单核，受支持的复位和中断模型。RX=false 不再提供手动读取硬件字节的旁路。公共故障、向量、调用 ABI 和静态平台栈继续保留。|
|S2 栈、任务、请求与缓冲|未修改上层控制器、身份或借用协议。保留父帧 LIFO、工作槽静止后重用、CheckedBook 和异步交付约束。验证默认及稀疏配方、迟到完成、协议冲突拒绝和即时回包。[测试](../../results/open-assembly/n22/stress.json)|裁剪不授予额外权限，不推导任意设备行为、任意直接策略或写前栈保护。|
|S3 裁剪证据|旧批准失效后，分别从全保护模式重审两个目标。仅原 Ready 边可按匹配凭据省略。修改机器文件后自动保留，手工请求省略失败，恢复后重新命中。[复核材料](../../results/open-assembly/n22/review/)|功能未选和检查可省略是不同判断。IR、差分装载节或 ELF 体积都不能作为省略安全检查的批准依据。|
|实验边界|原始运行、插桩和反向重建隔离。默认应用检验 ELF 与 IR 一致，矩阵对照逐节摘要。[方法](N22.md)|证据限定当前编译器、模块映射和输入，未证明任意未用源代码都被消除，也未证明完整 TCB 健全性。|
