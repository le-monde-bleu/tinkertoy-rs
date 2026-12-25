# 开放组装安全不变量台账

[原台账](../native/INVARIANTS.md) · [20 项操作基线](../../results/native/n8/contract-map.csv) · [阶段证据](N9.md) · [追踪](TRACKING.md)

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
