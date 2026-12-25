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
