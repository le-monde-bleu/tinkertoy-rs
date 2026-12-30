# 类型安全组装 · 安全不变量台账

[方案](P1-P20.md) · [追踪](TRACKING.md) · [覆盖清单](coverage.csv)

引用条目时同时给出阶段与编号，如 P9.5/F4，以区分历史同号条目。P1 记录最小同步调用，P2 增加单任务启动和陷阱返回，P3 增加应用能力与服务绑定。状态按阶段登记，待验条目保留为设计义务。N30 证据只能作为测试来源，不能直接授予新实现裁剪权限。

|编号与状态|资源、责任方与承诺|静态约束及运行时处置|证据、失效条件与下一步|
|---|---|---|---|
|B1 P1 已查|构建图由系统作者选择，产品不隐式依赖旧内核或实验工具|虚拟工作区只准两个本地库和一条依赖，解析结果不符即停止|[核验器](../../experiments/p1/verify.py) 检查实际包路径及依赖，隔离七个文件交叉构建。改清单、入口或引入生成代码后重查|
|B2 P1 已查|上层包禁用 unsafe 和标准库依赖|两个库根均声明 `#![no_std]` 和 `#![forbid(unsafe_code)]`，目标构建不得依赖主机测试代码|两端 release 库通过。新增依赖、宏或 FFI 时重查，P2 另审计启动宏和底座。这不能证明完整内存安全|
|A1 P1 局部通过|调用者拥有输入输出，服务只在调用期间借用。返回切片不能超过输出容量或活得比输出更久|固定长度数组、短借用与返回生命周期。`get(..len)` 越界返回 None，直接拒绝也返回 None|[接口](../../modules/src/services/mod.rs) 与 [正反例](../../systems/smoke/src/lib.rs)。成功回显与过长拒绝通过。失败不回滚已写字节，不能据此声称异步停写或事务提交安全|
|B3 P2 已查|系统安装策略，底座无上层依赖|三个本地包，底座和功能库均无依赖。检查实际 Cargo 图和入口。上层禁用 unsafe，宏生成桥接代码归底座|[实验回执](../../experiments/p2/results.json)。新增包、依赖、构建脚本、宏及路径引用时重审。P1 两包记录只适用 P1 提交|
|F1 P2 局部通过，P7 待验|底座独占机器帧、栈窗口和恢复权|上层只提动作。底座校验槽、帧、窗口后提交，非法目标不得恢复|单任务真实往返和主机非法恢复不提交已通过。跨任务恢复待 P7。更换平台、布局、ABI、回调或汇编失效。窗口检查不等于越界写前保护|
|F2 P2 已查|底座由同一份静态布局生成栈区和窗口|帧长度非零、对齐为二的幂、整个帧落在窗口内。参数从帧后起，末端不溢出。错误帧禁止进入策略|[Window 与边界测试](../../foundation/common/lib.rs) 覆盖零对齐、错位、短栈、越界与加法溢出。布局、汇编或寄存器集变更后重测|
|F3 P2 抽查通过|底座按目标 ABI 保存、解码和写回原调用者|ARM SVC 用 r0 与 r1，IA-32 int 255 用 EAX 与 EDX。主任务不提供恢复地址。寄存器探针不匹配进入故障路径|[ARM](../../foundation/arm/mod.rs) r4 与 [IA-32](../../foundation/ia32/mod.rs) EDI 各有两端普通版对照。只覆盖当前 ABI 样例。修改编译参数、陷阱入口或帧布局后复测|
|F4 P2 前提|机器状态初始化一次，入口串行化，真实栈和状态互不重叠|启动宏的静态存储、汇编入口、中断配置与链接脚本可信。本轮只启用同步陷阱|[安装入口](../../foundation/common/port.rs)。P8 开启异步中断时复核嵌套与重新进入。当前未证明任意上层安全或栈越界写前保护|
|B4 P3 已查|配方归系统，底座不得引用应用、配方或模块|工作区新增 tt-composition，仅依赖 tt-modules。底座保留 P2 的单一入口|[依赖图与运行](../../experiments/p3/smoke.json)。改回调、重导出、链接配置或清单需重查。B3 的三个包对应 P2|
|C1 P3 已查|系统选择服务提供者，应用声明必要编号|绑定要求 Service。实例化 Client 的实际调用必须能在同一配方中找到 ID，缺失时编译失败|[仓库外回执](../../experiments/p3/external.json) 的 provider 与 unbound。替换提供者或 IDs 时重新实例化。未使用代码及自写 Call 实现不在此保证内|
|C2 P3 已查|每张配方表内一个可用服务号只绑定一个处理函数|私有表项字段和常量构造拒绝 0–15 及重复编号。未知动态请求返回 None|duplicate 和 reserved 编译拒绝，主机核对上下界与未知请求。修改保留号、手写表或分派方式后失效|
|C3 P3 局部通过|配方选择的传输应到达配套的服务表|外部模板用同一个 Field，smoke 用同一个 Driver。借用设备传送标量，运行时有未知号拒绝路径|两端 smoke 验证正常、拒绝、再次正常。任意闭包的转发正确性、原始调用权限和服务语义未静态证明。P7 复核 ABI，P13 复核权限|
|T1 P4 已查|属性写入不截断，不污染其余字段|Packed 先检查 usize ID < 16 和优先级 < 4，再编码。拒绝保持原值|[256 种编码与边界](../../modules/tests/task.rs)。替换属性、状态编码或扩大范围重验|
|T2 P4 有条件|只有就绪且已接纳的记录进表。单控制器至多一条 Running|控制器只读查询、按合法边迁移。要求记录如实报告状态，更新级别不改变状态，无内部可变性旁路|[状态与失败路径](../../modules/tests/task.rs)。更换记录或 P5 接队列后重查。槽号可复用，不保证代次隔离|
|T3 P4 有条件|失败不占槽，已撤回记录只终结一次|初始化按值传递，资源守卫 Drop 回滚。拒绝接纳或撤回时回调不得遗留副作用。禁止终结 Running，成功撤回才取走记录|[失败与终结顺序](../../modules/tests/task.rs)、[下游复用槽位](../../experiments/p4/records.rs)。只覆盖正常返回及显式 retire，丢弃控制器不自动执行自定义终结器。物理栈仍看 S2|
|T4 P4 已查|默认永久任务无显式回收接口，共享栈不配 Reply，未读结果不覆盖|Retirable、Compatible 与 P3 Call 编号约束。已占用时拒绝再次调用|[拒编回执](../../experiments/p4/results.json)和主机调用计数。新增栈或 I/O 类型需重新核验，不代表机器调用授权|
|D1 P5 已查|同一 Multi 内至多一个 Running，只有 Ready 进入队列且不重复|先检查槽号、级别和源状态，再改队列。单核串行处理，假定存储正确实现 push、remove、top，比较函数满足严格弱序|[历史 FIFO 与十事件](../../modules/tests/scheduler.rs)。换存储、比较函数或候选规则重验。Fits 只声明容量，不能证明自定义实现正确|
|D2 P5 已查|声明的事件才可由 Assembler 发送，按任务属性创建须能读取优先级|Route 绑定 Handler，create_ranked 要求 Priority。直接使用 Multi 可发送全部信号，显式 Create 可由系统指定常量级别|[正反例](../../experiments/p5/client.rs)与[回执](../../experiments/p5/results.json)。这是配方接口检查，不是权限隔离。换路由、任务能力或开放内部可变入口重验|
|D3 P5 有条件|拒绝创建不占控制器槽位，撤回成功才终结|合作式接纳用 P4 回调同步 Create 和 Kill。满表不调用调度器，非法级别不入队。自定义处理器返回错误时须无副作用|[接纳与撤回](../../modules/tests/scheduler.rs)。共享 State 定义不等于共享状态存储。P8 接机器切换时须同步旧、新任务状态，复核中断和候选有效性|
|D4 P5 已查|标准时钟只扣当前任务预算，耗尽后重装并按策略重排|非零初始时间片，按级预算至少一拍，降级下限为零。无预算类型用单元类型|[轮转](../../modules/tests/scheduler.rs)、[降级与重装](../../experiments/p5/client.rs)。更换 Rules 或 Tick 路由重验；尚不保证实时性或公平性|
|A1 P6 已查|有效区间非空、在界且互斥，不因分配失败覆盖旧块|对齐器检查上溢，固定池检查位图尾部，FreeList 按序查间隙，Buddy 标记子树。常量对齐需匹配池步长及基址|[独立逐字节占用图与 256 B 回归](../../modules/tests/memory.rs)。仅覆盖记录的参数和序列。更换账本、对齐器或容量重验|
|A2 P6 已查|组合分配器只接收本实例签发的活动块，失败保留原块|Block 私有、不可复制，借用签发方。先核验实例，再归还，成功后清除所有者。Extent 仅为账本数据，不能访问内存或构造 Block|[错池、拒绝后重试](../../modules/tests/memory.rs)及[伪造、二次释放和提前销毁拒编](../../experiments/p6/results.json)。更改构造、可变访问或 Drop 重验|
|A3 P6 有条件|拒收任务时撤销逻辑预留，撤回失败时保留占用|reserve 交由 Recyclable 持有分配守卫。下游 Allocate 须提供同等析构语义。内置账本不可重入，析构时必须接受合法归还|[同一控制器五配置](../../modules/tests/allocator.rs)。故意遗忘、异常停机不保证归还。仅串行逻辑区间，不允许据此回收活动栈，仍待 S2|
|A4 P6 已查|切片堆只借出所属数据区，不暴露头部和其他池数据|Heap 独占切片。Region 私有，核对所有者和头标记，bytes 同时借用堆和区间。此接口显式 free，丢弃 Region 不自动回收|[分裂、跨堆拒绝、邻块数据及双向合并](../../modules/tests/memory.rs)。修改头布局、借用或裸指针入口重验|
|K1 P7 已查|静态表业务号不小于 16 且唯一，类型化客户端所需编号存在，唤醒例程具备 Wake|沿用 P3 的常量检查和 P5 的 Handle 约束。只约束实际求值的表及实例化的调用|[外部拒编](../../experiments/p7/external.json)。直接匹配、自定义传输、服务号与函数语义仍须核对|
|K2 P7 已查|调用者来自机器当前槽，错误请求不改变调度状态或消耗等待项|0 号可等待，1 号可通知。检查当前任务、对端、标签和参数范围。未知号返回原槽及拒绝码|[主机轨迹](../../modules/tests/dispatcher.rs)、[双端回执](../../experiments/p7/results.json)。需假定调度器错误无副作用、阻塞时保留对端、唤醒遵守约定。不能据此推断全局设备权限|
|K3 P7 已查|一次请求只选一个例程，正常返回含拒绝路径前后动作各一次|共用分派函数单次查找，钩子只收请求和决定的值副本。成功等待先记标签，正确通知后清空|[直接分派与表、整组与单例程对照](../../modules/tests/dispatcher.rs)。替换路由、钩子或服务后重验。标签可复用，无跨代防重放主张|
|K4 P7 有条件|返回值属于原调用者，恢复目标来自已校验保存槽|底座验证当前帧、参数窗口及目标，向原 sp 写回，再恢复目标。上层仅提交槽号和标量|[跨任务系统](../../systems/smoke/src/p7.rs)与 P2 边界测试。两端模拟器验证同步调用，未覆盖全寄存器、任意坏帧、嵌套或异步抢占。P8 复核时钟和设备事件|
|X1 P8 已查|静态栈表和任务入口来自同一份配置，首个运行槽为 0|stacks 在常量上下文拒绝无启动任务和越界级别，Layout 检查尺寸。start 在空调度器上发布初始任务，首选槽不符则拒绝返回调度器|[主机测试](../../modules/tests/execution.rs)、[编译与布局](../../experiments/p8/audit.json)。更换任务表、调度策略或目标栈布局重验。未就绪槽仍预留物理栈|
|X2 P8 有条件|时钟进入、阻塞唤醒和退出时，机器槽与调度器当前槽一致，已退出槽不再恢复|串行处理 Trap，先核对当前槽。Tick 选择同级任务，Terminate 对应 Retire，底座校验目标窗口。本配方保证阻塞和退出时仍有候选|[九任务系统](../../systems/smoke/src/threads.rs)和[两端轨迹](../../experiments/p8/results.json)。覆盖一次受控抢占和固定退出顺序，未证明任意交错、重新启动、越界写前保护或可回收栈静止|
|X3 P8 已查|事件完成按嵌套后进先出，队满和超深不丢已有事件|Events 只记活动 ID 和等待 ID，父帧由底座独占。深度 D 同时绑定 Policy。无父调用不允许返回，同层后继复用离开帧空间|[队列及深度反例](../../modules/tests/execution.rs)、[嵌套系统](../../systems/smoke/src/events.rs)。深度限制不等于栈字节预算。改 D、栈大小、调度规则或处理器栈用量需复核|
|X4 P8 有条件|在途处理器保持原入口，等待项启动时解析新绑定，不得注销活动或排队项|注册表由 Events 持有。替换可立即登记，注销先检查占用。自定义 Bindings 必须保证查找稳定且拒绝不改变原表|[稠密与稀疏注册表](../../modules/tests/execution.rs)、[在途替换回执](../../experiments/p8/results.json)。替换实现、开放其他写入口时重验|
|X5 P8 已查|共享栈配方不提供线程阻塞操作|事件入口不接收线程端口，Events 没有 Suspend。事件分派器拒绝线程阻塞号 22|[拒编记录](../../experiments/p8/audit.json)和嵌套处理器运行断言。仅限本接口及当前路由，不能阻止自旋或任意下游自行增加阻塞入口|
|I1 P9 已查|半帧不触发业务，完整消息只处理一次|Input 保留 8 B 缓冲和位置，读空立即返回，满帧复位后校验魔数。Monitor 只在空闲时发起采样|[七个切分点](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/roles.rs)及[两端串口](../../experiments/p9/results.json)。假设从帧边界开始且无丢字节，不提供任意错位重同步|
|I2 P9 有条件|阀门只在状态从开到关时确认，缺水走告警；共享栈恢复空闲现场|Gate 返回状态是否改变，合作式完成优先返回排队后继，无后继才续读串口。空闲恢复交给底座|[Actuator](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/actuator.rs)与[历史修正依据](../../experiments/p9/README.md)。依赖受控输入速率，等待队列仅 3 项，不保证无限突发或无损背压|
|I3 P9 已查|只有等待队首拥有当前接收区，写满 32 B 才唤醒，无等待者不读下一字节|固定槽映射到独占数组行。先写字节、更新进度，再移出等待队列并 Wake。读字服务检查调用者、进度与索引|[Readers](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs)、[三读者循环和第 97 字节](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/roles.rs)。假定串行 IRQ 与永久任务，改队列、取消、DMA 或动态复用时失效|
|I4 P9 已查|网关只发送成功转换的有效前缀，保留四字节二进制负载|协议解析以切片限定边界，写前检查容量。字值允许全 1，不将负载误判为状态码|[主机格式与拒绝用例](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/roles.rs)和[输出核对](../../experiments/p9/audit.json)。仅支持参考协议子集，非通用 CoAP 解析器|
|B4 P9.5 已查|底座无上层构件依赖，只持有被注入的策略状态|Config 给出静态参数，Startup 选 State，Policy 必须实现 handle。唯一安装宏仍属于可信胶水|[实际依赖图](../../experiments/p95/p2.json)与[分离状态实例](../../systems/smoke/src/clock.rs)。更换宏、构建脚本或依赖重验。回调的语义仍需配方负责|
|F4 P9.5 有条件|决策不能指定机器恢复地址，事件返回消费最近父帧|Context 仅提供当前槽、相对窗口、偏移及读函数。底座先查当前帧，另查目标槽及窗口，嵌套进入限单槽。九线程查询 25 由当前槽回答|[双端轨迹](../../experiments/p95/p8.json)与窗口、父帧和非法目标测试。启动问候仍可观察基址，不能推断地址保密。依赖串行入口、正确栈容量及复用前静止，未证明任意策略健全|
|K5 P9.5 已查|通用路由的保留号不得进入自定义键转换，转换失败或无路由拒绝|先过滤 0–15，再 TryFrom 和单次查找。拒绝保留调用槽。时钟客户端与实现复用同一静态表|[256 个编号](../../modules/tests/dispatcher.rs)和[两端时钟](../../experiments/p95/p7.json)。仅约束通用分派器，直接匹配仍须分别审核。机器输出 4 由后端单独校验。修改 ABI 或路由重验|
|B5 P9.6 已查|安装时栈数、工作入口与机器模型相容|从 STACKS 取 N。N 大于 1 必须有 WORKER，含延迟启动。DEPTH 非零仅允许单槽。机器收到有类型的入口，策略仍无权指定任意恢复地址|[缺入口、ABI、错槽数、混合帧](../../experiments/p96/probes.json)及[两端运行](../../experiments/p96/p8.json)。不保证工作函数本身正确，未在本轮运行重启路径。更换入口、帧或 ABI 时重测|
|F5 P9.6 局部通过|静态栈窗口总长可表示，实际配方的事件深度与父帧容量一致|Layout 逐项 checked_add，三处共享栈配方直接取 Driver::DEPTH。动态父帧深度、栈窗口和恢复目标校验保留|[两端 32 位溢出与无效布局](../../experiments/p96/probes.json)。独立写两个深度的自定义配方不受此等式约束。无法证明业务栈峰值满足预算|
|K6 P9.6 已查|所选直接路由键无重号、保留号，表客户端不等首次发送才验证表|service_ids! 用枚举判别值和 const，未知编号转换失败。Client 构造实例化时求值 TABLE，具体 Call 使用时核验服务存在|[直接键与空洞](../../composition/tests/dispatch.rs)、[拒编](../../experiments/p96/probes.json)和[下游](../../experiments/p96/external.json)。只检查已实例化路径。自写映射、通配分支、授权与行为语义需另审|
|A5 P9.6 已查|固定对齐非零，位图能表示所有空闲块且字节容量无乘法溢出|Constant::size 实例化断言。Pool::new 常量求值或运行时检查，位图尾部及多余字为零|[位图边界](../../modules/tests/memory.rs)、[短位图和两端溢出](../../experiments/p96/probes.json)。不验证物理基址、外部账本及跨设备别名|
|X6 P9.6 局部通过|通知的调度器与机器槽一致，Gateway 每个工作槽有一行缓冲|通知 SLOTS 同时约束 Multi 和 Config，Pair 的方法要求二槽。Gateway 使用 READERS 和一空闲槽派生全部尺寸，零读者拒绝|[真实配方变更](../../experiments/p96/probes.json)和[UART](../../experiments/p96/p9.json)。队列成员正确、读者顺序和进度仍须运行时维护。改变槽到缓冲行映射时重审|
|B10 P10 已查|生产图和实验控制分离，底座不导入上层|九包图，单目标单后端，独立下游路径依赖。检查 Rust 产品无全局堆调用，显式有界账本另查|[图](../../experiments/p10/results/p2.json)、[清单](../../experiments/p10/results/inputs.json)、[ELF](../../experiments/p10/results/disassembly.json)。新增包、ABI、构建脚本或分配入口时重验|
|X10 P10 已查|Events 保持待处理顺序，满时不写，失败不丢原项|len 小于容量后逆序右移。出队确认非空并查到处理器后顺序左移，缺失恢复深度。零容量只走拒绝|[事件测试](../../modules/tests/execution.rs)、[Miri](../../experiments/p10/results/miri.txt)、[两端](../../experiments/p10/results/p8.json)。改变移位、比较或绑定时重验，不推断任意外部注册表行为|
|F10 P10 有界证据|逻辑作业号不能变成未核验恢复地址，父帧与工作槽遵守原窗口|下游只把作业号作为返回值，真实切换由底座检查。启动 MSP、任务活动与写水位分开重放|[两端负例](../../experiments/p10/results/p96-check.json)、[栈与节](../../experiments/p10/results/report.json)。不保证栈最坏深度、越界写前保护或任意安全 Rust 上层健全性|
|K10 P10 已查|替换保持指定业务，移除实现不移除必要检查|直接与表路由未知号拒绝，钩子只看请求和决定。Linked、两账本及两设备使能做单点扰动，选中版必须先响应|[下游](../../experiments/p10/results/routes.json)、[扰动](../../experiments/p10/results/prune.json)。证据仅覆盖已测配方，工具链、绑定、状态布局或调用关系变化即重查。不得为 S1–S3 提前授权|
|G1 P10.5 已查|空闲槽只作后备，永久读者至多接纳一次|单核串行 START 先查槽 1 Vacant，只创建 1..SLOTS，调度器无运行者才映射到 0。当前机器槽一致性检查保留|[读者测试](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/roles.rs)、[存储替换](../../experiments/p105/results/linked/stats.json)。任务退役、并行接纳或可失败重试时需重审|
|G2 P10.5 已查|帧只属于对应读者，满帧才唤醒，零散字节不能跨请求拼接|阻塞时重置进度，无等待者不消费，u8 仅取 0–32，WORD 校验读者、完成度和索引，保留所有 u32 载荷|[Miri](../../experiments/p105/results/miri.txt)、[最终轨迹](../../experiments/p105/results/final/stack.json)。限永久私有 32 B 帧，不含取消或异步外借|
|G3 P10.5 已查|初始化不增加可信写入口，静态构造不共享可变状态|常量空队列与零帧按实例持有，保留独立父帧、窗口和服务判断。失败去掉数值格式化|[输入差量](../../experiments/p105/results/delta.json)、[复核](../../experiments/p105/README.md)。栈结论取决于编译器和输入，不能据此缩减安全预留|
|J1 P10.6 条件成立|同一配方和状态只为已绑定操作提供类型化调用|`typed_routes!` 从一个列表生成 `Provides<C,O>` 和表。表统一拒绝重复或保留号，客户端实例化时检查条目存在|[双端拒编](../../experiments/p106/results/reject.json)含同号异型、跨状态、原始号冲突。手写 Provides、任意传输闭包或自定义映射需另审，不是权限控制|
|J2 P10.6 已查|动态输入先解码，拒绝码不与类型化成功值相交|[serve](../../modules/src/services/typed.rs) 仅在已选操作解码成功时调用处理器。先检查回复能转为 u16 再转关联类型，保留 0xffffffff。调用者来自 Context|[替换及混合测试](../../composition/tests/typed.rs)、双端 65535 票号。业务拒绝后的回滚、编解码一致性和原始字错误语义由提供者负责|
|J3 P10.6 条件成立|创建失败不发布记录，所持内存可再次取得|[任务服务](../../modules/src/services/task.rs) 复用 Controller 的空位、Ready 和接纳判断，Init 失败短路。成功返回槽与调度选择。失败丢弃未发布记录|[有限池测试](../../modules/tests/job_service.rs)覆盖非法优先级、未 Ready、调度拒绝、满表。依赖调度器失败不改队列、资源所有者正确 Drop、系统按调度结果推进状态|
|J4 P10.6 条件成立|运行中或撤销失败的任务不终结，成功撤销的逻辑记录只消费一次|先用 Controller 检查可撤销性，Kill 成功后取走记录。I/O、外层、内层、基础字段、可回收资源顺序消费|[Miri](../../experiments/p106/results/miri.txt)和双端重复撤销、槽复用。依赖 Kill 撤清引用且拒绝运行中记录。旧槽号、在途写和物理栈最后访问仍需独立保护|
|J5 P10.6 已查|组合层不增加机器写入口，不强制携带未选服务|上层禁用 unsafe，沿用原陷阱和目标槽校验。无新增底座接口、堆分配器或运行时登记表|[配对复核](../../experiments/p106/README.md)含底座源码摘要与 10 对未选分配节。改变 ABI、编译器或配方后按影响重测。未证明完整可信基健全性|
|J6 P10.7 已查|底座不解析上层服务表，调度策略和通用分派器不依赖具体系统|tt-startup 与 tt-modules 各无包依赖，tt-composition 单向引用 tt-modules。系统只经 Context 和 Action 连接机器，Dispatcher 仍只见槽、编号、标量和借用状态|[依赖图](../../experiments/p107/results/p2.json)与[无组装库双端实测](../../experiments/p107/results/standalone.json)。底座八个核心文件及链接输入未变。引入反向依赖或改动入口时重查，不作完整内存安全证明|
|J7 P10.7 已查|表和直接映射不绕过保留号、调用者身份及前后动作规则|表构造与查找同属 Dispatcher。服务号范围仍从 16 开始。先过滤保留号再尝试自定义键转换。Client 只在所选配方存在对应条目时调用，typed_routes 仍绑定状态和操作类型|[分派测试](../../modules/tests/dispatcher.rs)、[旧接口和混合表](../../composition/tests/typed.rs)、[双端拒编](../../experiments/p107/results/reject.json)。直接手写 match 的业务权限检查仍由系统负责|
|J8 P10.7 已查|按需裁剪不删除被选服务，未选路径不因转导出强制驻留|诊断构建对六条路径加独立标记，分别检查正负样本。正式配对检查输出、静态状态、栈预留和文件量|[裁剪证据](../../experiments/p107/results/prune.json)与[适用范围](../../experiments/p107/README.md)。工具链、特性或路由变化后重测。标记不能证明所有机器指令均可归属某构件|
|J9 P10.8 已查|协议库不持有业务状态。策略变更不改变共享消息格式|Monitor 严格低于 30 或高于 50 才触发对应事件。Actuator 每实例持有独立布尔状态，只报告实际变化。Gateway 检查读写边界，仅提交成功长度|[应用测试](../../experiments/p108/host.txt)与[六组回放](../../experiments/p108/uart.json)。失败不保证输出缓冲区原值不变。修改阈值、选项或容量后复测|
|J10 P10.8 已查|业务字节一致，启动地址与实际栈匹配|[核验器](../../experiments/p108/check.py)核对镜像哈希、输入及分片。仅对 Monitor 和 Actuator 的启动字节 4–7 按 ELF 的 STACKS 和平台间隔独立验证，其他输出逐字节比较|ARM 间隔 16 B，IA-32 为 0。变更布局、符号或握手格式后重验。该检查不证明运行栈永不溢出|
|J11 P10.9 已查|三个应用无工作区继承、内核或相邻应用依赖|[逐个脱仓](../../experiments/p109/independent.json)，只带 Cargo.toml 和 src，核对单包依赖图、主机测试与两端库构建。系统实现 SensorPort 和 ValvePort|改清单、应用或端口后重验。独立库不等于独立启动镜像，端口实现的语义仍由系统负责|
|J12 P10.9 已查|同步调用失败或报告超长时不经该入口提交应答|[invoke](../../modules/src/services/mod.rs) 对成功长度取受检前缀，Gateway 只发送 Some 内的切片。[主机测试](../../experiments/p109/host.txt)与[UART](../../experiments/p109/uart.json)覆盖演示和实际接线|不回滚临时写入，不证明处理器如实报告已写长度。变更处理器或发送路径后重验|
|J13 P10.10 已查|任务服务接纳成功后才能发布，撤回成功后才可终结|[控制器替换与回滚](../../modules/tests/job_service.rs)覆盖内置控制器和单槽替代。Retirable、Status、Priority 和 Handle 仍在调用点约束|外部控制器须兑现提交顺序，调度端拒绝时须保持状态。逻辑槽回收不能证明机器栈已停止访问|
|J14 P10.10 已查|内置 Client 调用非保留且已声明的 ID，类型化调用还需匹配签名和操作|[静态表](../../modules/src/dispatcher.rs)继续检查重复、保留号。Catalog 自动取自该表。[独立拒编](../../experiments/p1010/check.txt)检查缺号、缺凭证与保留号|外部自定义 Catalog 和 Provides 可能与真实处理器不符。直接调用其他传输不受 Client 约束。更换映射或签名后重验|
|J15 P10.10 已查|调用客户端可脱离分派器编译，服务不直接使用内置 Controller|[七组隔离编译](../../experiments/p1010/check.py)与 Cargo 图检查。机器 ABI 配套边界保持|覆盖当前源码及默认配置，允许传递依赖。名称扫描不能排除别名绕行。新增模块或特性时复核|
|J16 P10.11 已查|上层展开后不定义不安全入口，底座不反向依赖上层|[逐目标展开](../../experiments/p1011/lcs-after.json)记录 8 库和 8 二进制。仅底座命中。安装宏只绑定安全函数，Machine 与真实入口私有|覆盖当前检查配置。宏、特性、依赖或工具链变化后重验。更新 F4、B4 的宏边界，保留其初始化与串行化前提|
|J17 P10.11 已查|入口参数及存储来自同一组装，异常只能在初始化后按约定进入|[底座](../../foundation/common/port.rs)按类型生成布局，ARM 在寄存器传参，IA-32 按栈 ABI 传参。检查 ELF 入口、状态及栈尺寸和不相交。[负例](../../experiments/p1011/reject.txt)覆盖私有机器、错误深度和两个不同策略|信任复位和串行异常入口、链接器、编译器及脚本。符号冲突检查不证明任意链接输入安全，未证明运行栈不越界|
|J18 P10.11 已查|单槽无需跨槽恢复，父帧按原有 LIFO 保存|[线程与事件](../../experiments/p1011/p8.json)、[寄存器](../../experiments/p1011/p2.json)及[主机状态模型](../../experiments/p1011/miri.txt)。多槽仍先核验目标才提交|Miri 不执行机器汇编。更改保存、嵌套、槽数规则或 IRQ 入口需重验|
|J19 P10.11 基线 已查|Gateway 只替换就绪策略时，接口须兼容，等待路径与业务回执保持|[双边替换与缺接口拒编](../../experiments/phase1/results/swap.json)。四个永久任务、九个分片请求，原始响应相等|更改容量、队列、阻塞协议或调度关系重验。未证明任意实现无重复、无丢失或公平，S3 仍待验|
|J20 P10.11 基线 已查|栈测量不改目标镜像，现场归属及挂起深度可重放，性能探针只在主机运行|[离线核验](../../experiments/phase1/verify.py)关联六个 ARM 镜像、SP 轨迹和双版本 Gateway 样本。原样 C++ 不作运行证明|目标 ABI、保存位置、栈布局、设备地址、编译器或探针改变需重验。活动栈与水位均不能保证写前保护，业务相等不证明所有权安全|
|J21 P10.12 已查|定长 1–32 B，变长按 32 B 分块。两者同步借用初始化的本地副本，底座按调用者栈窗口校验，不接受上层指定的裸地址|[两平台正负例及裁剪](../../experiments/p1012/results/probe.json)、[六个回执](../../experiments/p1012/results/final.json)。保留原服务号、长度回执与 ABI|改变传输长度、同步语义、DMA、栈布局或服务号时失效。编译期长度不能代替运行时地址核验|
|J22 P10.12 已查|内联接收处理保持分片状态、事件归还和栈窗口。启动通告为 tt_stacks 加平台间隔|[活动栈及联合峰值](../../experiments/p1012/results/p9-actuator.json)、[冷构建脚本](../../experiments/p1012/check.py)。观测 72+176 B，未缩减预留|更换工具链、事件深度、处理器或异常入口需重测。未证明最坏栈界和所有中断交错|
|J23 P10.13 已查|当前任务层只导出 write。数组在 1–32 B 时按 N 特化，其余走分块，空输入不发起服务。替代 J21 定长入口的超长拒编规则，保留局部副本、同步返回及两端窗口检查|[边界与回执](../../experiments/p1013/results/after.json)、[两端路径及拒编](../../experiments/p1013/results/paths.json)。私有 port 内的 Output 不允许下游另行实现。三应用 ARM 栈及两端 BSS 不变|重导出 trait、增加输入类型、更改分块上限、异步借用或目标 ABI 均需重验。裁剪取决于实际调用集合，不保证多种特化的体积不增长|
|J24 P10.13 补测|生产镜像绑定冻结提交，实验 FFI、主机桥接和观测插件不进入可信底座。三节点只在完整帧下验证转发、缺水及恢复，启动地址按角色单独处理|[原始帧](../../experiments/compare/results/p9.json)、[闭环记录及限制](../../experiments/compare/README.md)、[离线复核](../../experiments/compare/verify.py)。四套各 4 次确认、3 次缺水和 3 次正向翻译|主机代封装，未证明并发多请求、恶意帧、任意时序、网络可靠性或跨构件资源契约。修改协议、服务或线程优先级需重验|
|J25 P10.13 补测|按 ELF 绑定栈区，软件保存和硬件 PSP 分开，Zephyr 的线程控制块保存不重复计入栈。预留、活动峰值和联合峰值分别报告|[节表](../../experiments/compare/results/layout.json)与 12 份 SP 重放，观测到各任务，跟踪未触发越界检查。运行版 C++ 保留 UART 和空闲现场修正|有限轨迹不能证明最坏栈界或写前保护。切换汇编、板型、栈布局、负载或优化参数变化需重测。不得根据独立峰值和直接缩栈|
|J26 P10.15 已查|事件节点只声明一份 DEPTH 用于机器与 Events。生成入口把正常返回的单元结果接至发散完成函数。活动 ID、重绑和后继帧规则保留在策略侧|[错误返回类型拒编及标记](../../experiments/p1015/results/probe.json)、[两端回执及 ARM 栈](../../experiments/p1015/results/recipe.json)。三个 ARM 镜像哈希与 P10.13 一致|宏不保证用户逻辑会返回或只完成一次。变更完成服务、入口 ABI、嵌套深度或空闲策略需重验|
|J27 P10.15 已查|表分派简写沿用原保留号与未知号拒绝，caller 由 Gateway 从 Context 读取，合法载荷可含全一值。空钩子仅用于未选注入器的路径|[全部服务号与两类载荷](../../modules/tests/dispatcher.rs)、[主机记录](../../experiments/p1015/results/host.txt)、两端 Linked 替换与裁剪标记|接口自身不认证 caller。改用自定义映射器、钩子、调度策略或传输方式时重查来源及阻塞唤醒顺序|
|J28 P10.16 已查|Routed 将 Tick、Receive 与服务分开。保留号不进入解码，解码失败返回当前任务和错误值。调用者来自机器 Context，排队成功只恢复当前任务|[分派测试](../../composition/tests/machine.rs)、[交叉替换和裁剪](../../experiments/p1016/README.md)|不自动认证服务权限。更换 Key、Policy、事件投递或机器 ABI 后重查调用者、返回值及进入处理器的时机|
|J29 P10.16 已查|FrameReceiver 要求 N 非零，暂缺时保留半帧，整帧同步借用，拒绝后从下一帧继续，成功后不预读|[接收测试](../../modules/tests/frames.rs)、[零长编译负例与两端记录](../../experiments/p1016/README.md)|依赖输入保持定长对齐。无丢字节重同步、持续坏帧处理时限、DMA 或异步取消保证。更换输入源或帧边界需重验|
|J30 P10.16 冻结复验|两目标默认组装不引入底座，显式 machine 路径单向依赖底座。所测上层展开无 unsafe 等命中，6 个 Rust 应用镜像未发现所查分配符号|[依赖及裁剪](../../experiments/final/results/probe.json)、[符号](../../experiments/final/results/symbols.json)、[LCS](../../experiments/final/results/lcs-after.json)、[入口拒编](../../experiments/final/results/entry.txt)|限所测特性和工具链，单凭符号不能证明任意配方零分配。底座接口、汇编、链接或宏变动需重查|
|J31 P10.16 冻结复验|指定分片与事件序列下完成接收、唤醒及返回，替换就绪队列不改变所测 FIFO 回执。六份 ARM SP 轨迹分别绑定 ELF，分开核算独立峰值、联合峰值与预算|[轨迹及回执回放](../../experiments/final/verify.py)、[队列替换](../../experiments/final/results/swap.json)、[Miri](../../experiments/final/results/miri.txt)|未证明任意输入的栈上界、无饥饿或异步缓冲安全。更换入口、任务数、栈、协议或编译选项需重测。S1–S3 状态不变|
|P11/S1 边界已查|P10.16 当前任务和帧长核验有效。E1 已消费后拒绝重取，但私有槽号在复用后不能识别延迟领取者|[真实接口与扩展调用](../../experiments/p11/probe.rs)。受控调用 A 后复用同槽，旧编号取走 B|永久任务原接线未观察到错误。新增延迟入口、身份或重启时，须核验域、代次与消费者权限|
|P11/S2 边界已查|替换为单字节接收器可提前唤醒。逻辑 Blocked 和错误的撤销确认可触发过早终结|[宿主记录](../../experiments/p11/results.txt)。取消不能代替停写。正确对照在 Stop 前保留占用|接收器协议不匹配与模拟保存未结束分列。未操作真实物理栈，P14/P15 仍需最后访问证据|
|P11/S3 模型已查|错误队列移除后仍可返回旧候选。通知满时应保留原值，领取期间不重复授权，消费失败允许重试|[两强对照](../../experiments/p11/strong.rs)覆盖 17 对联合状态、340 项转换和 19 步贯穿用例|单槽两代次串行模型，Stop 可信。替换完成、通知或消费语义后重验。未证明生产通道与任意外部副作用安全|
|P12/S1 永久接线已验|池私有签发，Writer 和 Receiver 不可复制。领取核对域、活槽、代次、就绪和接收端。票据可复制|[下游编译](../../experiments/p12/results/downstream.json)与[宿主和 Miri](../../experiments/p12/README.md)覆盖不同池、跨任务、旧票据、越界、丢失和耗尽。失败拒绝或保持占用|依赖真实调用者和私有池接线。转交接收端、暴露池、重绑定或改变代次表示须重验|
|P12/S2、S3 局部已验|CPU 写满才发布，控制器计到 32 才唤醒。领取完成后方可复用|[分片、单字节替换与并发](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/batch.rs)，[两端回执与原始服务拒绝](../../experiments/p12/results/machine.json)|只保证当前写入和交付路径。替换 Sink 仍需验证内容，未涵盖设备停写、撤销或外部副作用|
|P13/S1 回调已验|底座只借出本次陷阱的接收操作和本次握手的发送操作。独占借用可顺序重借，不能逃逸。Device 由底座构造|[P12/P13 下游对照](../../experiments/p13/results/host.json)、[双端业务](../../experiments/p13/results/machine.json)。RX 关闭时无字节|授权策略仍可消费数据，不能推断设备全局独占。改变 Context、greet、启动时序或设备映射后重验|
|P13/S1 共享发送与调用者已验|应用只见业务端口或数据。任务态 write 共享，Device::call 和 invoke 不能发起保留操作，公开业务请求仍核对真实调用者|[依赖与入口](../../experiments/p13/README.md)、[两端错误调用者](../../experiments/p13/results/caller.json)。Gateway 空闲任务不能绑定或领取，工作任务不能启动或未申请即接收|直接依赖底座可共享发送。跨分片不保证原子。新增依赖、重导出、原始 Policy 或代理调用时重验|
|P13/S1 订阅与中断已验|配置在安装期选择，Routed 的 tick 仅传槽号，订阅不授予配置权。中断返回保持所测状态|[路由测试](../../composition/tests/machine.rs)、[临时观测](../../experiments/p13/results/irq.json)覆盖两端嵌套事件和定时抢占，底座生产代码不引入屏蔽操作|依赖串行陷阱及现有优先级。未证任意屏蔽组合和嵌套硬件 IRQ。修改向量、优先级、门类型、恢复原语或订阅接口后重验|
|P14/S1、S3 CPU 写入已验|满帧才消费写权产生 Complete，发布一次。短帧归还原写权，完成后未发布仍不可领|[编译对照](../../experiments/p14/results/compile.json)、[宿主与 Miri](../../experiments/p14/README.md)及双端批量 Gateway|CPU 同步写入。外借、设备写或新增旁路须重验|
|P14/S1、S3 就绪成员已验|Checked 核对来源域、槽与序号，验完成员顺序才提交。失败保留已接纳成员，序号可跳过不回绕|[替换与故障注入](../../modules/tests/protection.rs)覆盖错误候选、满队列、移除无效、接纳撤销及轮转丢失|限单级、独立值快照、操作终止。更换存储须重验快照独立性。原始 Multi 和外部副作用不在此结论内|
|P14/S2 栈最后访问已验|初始化回执先于发布。撤销资格后仍隔离，最后保存完成且旧恢复入口清除才交付回执，匹配实例只可取回一次|[逻辑 guard](../../composition/src/machine/workers.rs)延迟保存、缺证隔离、重试。[两端实际机器](../../experiments/p14/results/machine.json)同窗两代、Discard 与 Retire|限延迟建帧、唯一控制器、同步回执及串行机器入口。直接绕过控制器、延迟回调、多核、改写帧顺序或分配器语义需重验|
|P15/S1 Full 身份与写权已验|来源通道、槽、客户端、代次匹配。Endpoint 唯一决出完成或取消。Loan、Sealed、Delivery 不可复制|[下游编译](../../experiments/p15/results/compile.json)、[错误域和凭证遗失](../../modules/tests/full.rs)。短帧保留写权，跨域交付归还原凭证，耗尽拒绝|依赖唯一 Full、授权方保管通道、调用者与响应标签可信接线。独立 Endpoint 要求连接键不重用。改变键、签发或调用入口后复验|
|P15/S2 CPU 停写已验|取消、封存和请求停写均不能解锁。唯一写者给出完整值或中止，管理者 Acquire 观察归还才可收尾。缺证保持占用|[两端回执](../../experiments/p15/results/machine.json)、[并发 Miri](../../experiments/p15/results/miri.txt)、[原子顺序](../../experiments/p15/README.md)。复用后拒绝旧完成和旧停写命令|限独立 CPU 写者，不能外推出设备 DMA 静止。更换写者、归还通道、原子顺序或硬件协议须重验|
|P15/S3 Full 交付已验|队满保留原值。唯一领取凭证，消费失败恢复 Notified，成功只提交一次。确认丢失只重发确认，确认后方可再签发|[P11 贯穿用例](../../experiments/p15/results/replay.txt)、[单槽与双槽枚举](../../experiments/p15/results/model.txt)核对占用和提交历史。遗失领取权时隔离|限单项通知及失败无不可逆副作用的消费者。更换通知、消费、确认语义或优化检查后重验。P16–P18 的裁剪与替换保证仍待验|
|P16/S1 选择已验|Direct 可合并记录。Split 需要独立回执，未知关系不能自动获得 InSlot。手选同样受约束|[类型等式与延迟回执](../../modules/tests/selection.rs)、[编译拒绝](../../experiments/p16/results/compile.json)、[两端产物](../../experiments/p16/results/machine.json)|新增可重放发布、外部写者或返回入口须重新审查，不继承 Direct 证据|
|P16/S2 归还已验|槽字地址、槽、客户与代次绑定。MAX 只表示封存，未交回不能收尾。取消仍需等待归还。Split 单有 READY 不足以放行|[池上界与宿主](../../experiments/p16/results/host.txt)、[定向 Miri](../../experiments/p16/results/miri.txt)、[模型](../../experiments/p16/results/model.txt)|要求独占管理者、单写者和非回绕代次。改变步长、上界、Acquire/Release 或复用时机须重验。无 DMA 保证|
|P16/S3 交付和成员保护保留|保留背压、一次提交、旧请求拒绝。就绪 order 仍是唯一实例账本，未提供关闭入口|[重放](../../experiments/p16/results/replay.txt)、[队列替换与回滚](../../experiments/p16/results/host.txt)|P15 消费假设不变。队列若改为共享实例表需另证等价|
|P17/S1 局部所有权已验|Inline Stage 借用不能随结果逃逸。Closed Session 仅允许按本实例当前编号提交，拒收保留值，禁止覆盖和重复提交|[编译负例](../../experiments/p17/results/compile.json)、[重试与替换](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/mixed/tests/local.rs)|假定本地值、无后台设备写入、拒收无副作用。会话编号非跨实例凭证|
|P17/S2 串行采集已验|未决请求拒绝重叠，取消后旧响应不能入队，队满不清除当前标签。校准和日志各自维护状态|[宿主与 Full 回归](../../experiments/p17/results/host.txt)、[Miri](../../experiments/p17/results/miri.txt)|限单连接、不回绕编号和遵守失败不变约定的 FIFO。取消采集不代表日志停写|
|P17/S3 日志归还已验|日志预留失败不提交控制。写者封存后管理者读取实际代次，归还前不复用。两次交付分别确认|[两端回执及裁剪](../../experiments/p17/results/machine.json)、[交接顺序](../../experiments/p17/README.md)|CPU 写者及内存日志。确认不等于持久化，未覆盖真实 DMA 或任意调度。替换归还入口重新核对 P16/S1–S2|
|P18/S1 槽与请求身份|Lane 私有绑定同一物理槽的唯一接收端和归还记录，不能复制。管理者按槽、域和代次核对活动请求|[编译约束](../../experiments/p18/results/compile.json)、[banks、domains、cancellation](../../experiments/p18/client/checks.rs)。反接槽映射与放宽代次均被检出|授权顺序由可信组装者保证。换库重验 placement，换完整服务同时重验签发和验证。已绑定的槽不自动回收|
|P18/S2 生产与归还|写入、封存、归还分别执行，普通完成不能释放活写者。丢失写权凭证保持隔离|[生产与储存替换](../../experiments/p18/results/runs.json)、[模型](../../experiments/p18/results/model.txt)、[Miri](../../experiments/p18/results/miri.txt)|默认模型不替外部服务背书。下游限固定单字节 CPU 写者，受信接线调用 seal/release。更换写者或发布路径重验 bytes、publication|
|P18/S3 通知与提交|Full 持有占用位和阶段，队首匹配后才允许领取。拒收保留通知与值，提交后只确认一次|[依赖图](../../experiments/p18/ledger.json)、[两端回执](../../experiments/p18/results/boards.json)。漏写拒收与背压的关系会漏选失败用例|假设队首稳定、拒收无副作用。换通知、消费或集中服务重验 notice、acceptance、delivery。未知关系全量复核，测试结果不授予 Auto 资格|
|P19/S1 资源归属与恢复|部分写者退出前拒绝复用，旧代次不能完成新请求。满队列和拒收允许重试，确认一次，闭环结束两槽 Free|[Edge 两端回执](../../experiments/p19/results/work.json)、[Sampler 五方案](../../experiments/p19/results/sampler.json)、[对照模型](../../experiments/p19/README.md)|CPU 写者、2 槽、单通知。Edge 注入固定顺序，独立写任务另测。更换停写证据、传输或通知实现须重验身份、发布与交付|
|P19/S2 告警与控制顺序|高温必须取得对应序号的告警回执，嵌套返回后恢复原事件。重复或无授权控制拒绝|[告警分派](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/alarm.rs)、[控制](../../apps/edge/src/lib.rs)、[双端输出](../../experiments/p19/results/work.json)|确定性反馈和同步嵌套事件。异步抢占或真实设备接入须重验事件顺序、访问结束与输出副作用|
|P19/S3 可信边界与预算|产品底座未改，新增上层禁止 unsafe。静态池与栈有界，检查两端镜像分配符号。Lifecycle 只在提交后回收一次|[镜像检查](../../experiments/p19/common.py)、[水位](../../experiments/p19/results/water.json)、[生命周期](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src/lifecycle.rs)|水位仅为已测 ARM 路径。固定读者批量提交不能代替可取消协议。加载内容相同仅支持本次测量复用，不能授权新组合省略检查|
|P20/S1 身份与权限|底座限域借出设备操作，Lane 持有接收者与归还记录，实例表校验就绪成员。错域、旧代次、伪造或复用凭证拒绝|[权限正负例](../../experiments/p20/results/rights.json)、[宿主](../../experiments/p20/results/host.txt)、[Miri](../../experiments/p20/results/miri.txt)|仅覆盖受检入口。改变签发、槽域、设备接线或候选来源须重验。持有资源不代表动作必然完成|
|P20/S2 最后访问|取消不释放槽，独立停写保留归还凭据。撤销成员后仍须等最后一次保存与失效回执才能回收栈。无证据保留资源|[机器路径](../../experiments/p20/results/machine.json)、[五方案](../../experiments/p20/results/paired.json)、[闭环与六次回收](../../experiments/p20/results/boards.json)|依赖底座同步回执、单核 CPU 写者与真实停写。更换 ABI、DMA、分离发布与归还须重验，不能沿用槽内裁剪|
|P20/S3 提交与失败恢复|Full 保持通知与待交付值直至接收成功。仅成功一次，队列满与拒收可重试。关日志不改变控制输出|[关日志](../../experiments/p20/results/off.json)、[故障复验](../../experiments/p20/results/replacement.json)、[结论与局限](../../experiments/p20/README.md)|消费失败无部分外部副作用，通知实现遵守队首语义。删边可漏测 pressure，未知依赖须全量复验，复验结果不授权省略检查|
|P21/S1 独立调度与等待队列|Gateway 用 Schedule 和三种 Handle 限制调度器，Fits 声明等待容量。错误队首在读 UART 前被拒，读者域、代次及领取仍受原池限制|[控制器](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs)、[负例](../../experiments/p21/results/wake.txt)、[定向 Miri](../../experiments/p21/results/miri.txt)|Fits 不证明 FIFO 或排他性。必须准确报告成员状态、按到达顺序删除指定项。错误队首可能持续阻塞。更换策略或队列要重验分片、唤醒和次序|
|P21/S2 最后访问与配套选择|Lifecycle 候选仍经 Workers 核验，回收必须有底座提交回执。Sampler 与 Edge 的 Port 和 Mode 决定归还记录，Split 不能省略独立归还|[独立替换回执](../../experiments/p21/results/swaps.json)、[默认产物](../../experiments/p21/results/after.json)|替换交接策略须保持请求身份、取消停写顺序与回执语义。仅测受支持 CPU 路径，不外推 DMA 或任意策略|
|P21/S3 发布和提交|满 32 B 才发布、出队、唤醒。分片暂空保留进度。Pipeline 仍依赖拒绝无副作用，告警必须同步嵌套并匹配本轮键|[宿主](../../experiments/p21/results/host.txt)、[两端报告](../../experiments/p21/README.md)|注册表需保持 ID 与重绑语义。不可将同步告警直接换为延迟执行。新队列、接收者或业务提交端需重新验证背压和一次提交|

P10 核对实际入口及目标端证据。P20 按具体资源实例、配方和声明逐项复核。尚未迁入的路径保持待验。

## P22　独立组装工程与共享代码边界

|性质|强制或检查点|证据与边界|
|---|---|---|
|系统独立选择|每个应用系统只提供一个同名二进制，独立安装 Driver。共享库不引入其他系统的启动入口。底座、modules、composition 和 apps 与 85fa0f2d 相同|[依赖](../../experiments/p22/results/dependencies.json)、[独立构建](../../experiments/p22/results/isolated.json)。Edge 显式复用 Thermal、Sampler 的应用库。独立构建不代表进程隔离|
|可信边界与裁剪|上层保持 forbid(unsafe_code)。共享适配源码继承调用工程的限制，底座不引用配方。逐字接收不实例化批量池，池、栈及 .bss 与旧版逐项比较|[配对结果](../../experiments/p22/results/paired.json)、[复核](../../experiments/p22/audit.py)。检查无堆分配符号，不作完整 TCB 健全性或所有死代码消除证明|
|调度与接收|Gateway 就绪与等待队列独立注入。Fits 约束等待容量，Handle 与 Route 要求 Wake。拒绝无效队首后才能读串口。接收完整帧后发布、移除等待项并唤醒|[拒绝用例](../../experiments/p22/results/rejected.json)、[宿主](../../experiments/p22/results/host.json)。替换仍要求队列遵守 FIFO 和删除语义|
|跨构件资源契约|Sampler、Edge 保持身份、写权、停写与一次交付。Pipeline 和 Edge 沿用拒收无副作用与序号匹配。告警同步嵌套，Lifecycle 持有最后访问回执才回收|[两平台运行](../../experiments/p22/results/after.json)、[独立替换](../../experiments/p22/results/swaps.json)。共享实现变更需复验所有调用方。沿用 P21 信任前提，未新增设备停写保证|

### P22 补充评估 · 安全证据边界

|核验项|证据|限制|
|---|---|---|
|可信底座与上层隔离|[宏展开与链接行](../../experiments/p22-eval/results/boundary.json) 覆盖 ARM 与 IA-32 各九个配置。宏展开敏感项只命中 tt-startup。两种 Gateway 底座命中行在 ARM 同为 70，在 IA-32 同为 69|链接行是 LLVM 调试位置统计。未证明全部底座 API 健全。对照 RTOS 适配的 FFI 与 MMIO 不进入 P22 镜像|
|缓冲池写权、交付与拒绝|[主机 72 项](../../experiments/p22-eval/results/host.txt)、[Miri 71 项](../../experiments/p22-eval/results/miri.txt)。bounded_full 在主机核对 78429 条边，零不匹配。Gateway 批量与逐字响应通过同一校验|有界模型与有限负载，不能用通过率推断其他系统的安全性或任意设备停写|
|镜像与测量一致性|[离线核验](../../experiments/p22-eval/audit.py) 对照 P22 固定镜像、运行闭环、栈重放、物理布局和性能记录，分开记录独立和与联合峰值|活动深度仅表示观测范围，不据此缩减栈或主张越界前强制保护|

## P22 后续 · Gateway 批量接收的作用域借用

- **身份和发布**。沿用真实调用者绑定、槽位引用相等、代次和 READY 校验。独占写权、完整帧发布及代次耗尽拒绝保持不变。错槽、异池、重放、尚未发布都不执行读回调。
- **读取和复用**。with_frame 持有 Receiver 的独占借用，私有构造的 FrameView 只按值返回 Option<u8>。for<'v> 将视图借用限制到回调，返回类型与 'v 无关。Acquire 观察发布后，成员字节可 Relaxed 读取。回调返回后才 Release 写下一代 FREE。复制交付在同一回调内生成自有数组，解析前即释放槽位。两条路径共用同一释放点。
- **异常和范围**。解析拒绝仍是一次正常消费。回调不返回会占用槽位，主机异常展开不会提前释放，不能保证业务副作用恰好一次。目标 panic abort。只讨论现有 CPU 生产者协议，不引入 DMA 停写或任意交错下的活性保证。
- **验证**。两平台三配置的上层展开敏感项均为 0，可信可达行 ARM 70、IA-32 69。逐字路径无缓冲池，批量无需堆分配。编译反例覆盖逃逸、重新申请、访问私有字段、伪造和写入。见[测试、裁剪及边界记录](../../experiments/p22-delivery/README.md)。

## P23 · 请求与事件构件化

|范围|必须保持的关系|证据与限制|
|---|---|---|
|请求身份和形状|0 为空闲，读者从 1 开始。L=R+1，R>0，1≤N≤255。逐字访问需 N 为 4 的倍数。机器当前槽等于调度器当前槽，从 Context 取 caller。授予前检查当前读者、槽及序列|[实现](../../modules/src/services/requests.rs)、[编译拒绝](../../experiments/p23/results/reject.json)、[3 B 非整字池用例](../../composition/tests/receiving.rs)。服务表只绑定该系统的池，不能把相同形状当成相同资源身份|
|写权及完成|无合法阻塞队首不读字节。分片暂空保留写权和计数。写满后发布，再出队、唤醒。READY 前不能消费，视图结束后才允许复用|[Miri](../../experiments/p23/results/miri.txt)、[双平台替换](../../experiments/p23/results/swaps.json)。内建 Writer 实现保证写入、发布顺序。第三方 Sink 不能自行决定唤醒时刻，仍须保证数据语义，队列须遵守 FIFO、调度器须遵守状态转换。未推广至 DMA、可撤销线程和任意长度流|
|分派与事件|RX 或指定的零返回成功服务才补读，未知、拒绝、数据读取和 tick 不消费 RX。周期到达时只在空闲投递，完成优先返回排队处理器，无候选再轮询。调用授权仍由配方检查|[对照](../../experiments/p23/results/after.json)、[定向检查](../../composition/tests/receiving.rs)。要求正确选择成功码为零的服务号。finish_event 限单空闲槽的事件配方|
|安全边界与裁剪|foundation 不依赖上层。服务只接收标量、队列接口和受限字节读取能力。未选择的接收器与池不强制分配，无新 unsafe 或堆依赖|[展开与可达行](../../experiments/p23/results/boundary.json)。十个镜像敏感命中仅 tt-startup，事件内核无 requests.rs 可达行，逐字无池。单核 CPU 写者假设不变，未声称对任意可替换实现完成 TCB 证明|

## P24 应用独立性与权限边界

|不变量|保持方式|证据及边界|
|---|---|---|
|应用不依赖机器底座，回调只接入所需操作|八应用无内核依赖。foundation、modules、composition 未改。设备、任务栈和服务授权留在系统|[独立编译测试](../../experiments/p24/results/isolated.txt)、[20 个配置](../../experiments/p24/results/boundary.json) 的敏感展开仅在 tt-startup，未见堆分配入口。无完整健全性证明|
|Gateway 输入不能越过借阅期，拒绝或超长不发送|处理回调只返回可选长度，输出经 get 检查。申请、发布和释放由系统接线，应用不能持有输入租约|[独立测试](../../experiments/p24/apps.rs)、[接收与视图 Miri](../../experiments/p24/results/miri.txt)。长度合法仍要求处理器正确填充输出|
|停写前不复用，拒收后可重试，成功只确认一次|Sampler 应用决定何时重试，系统侧执行 claim、commit、ack。Edge 按原序列检查迟到、停写、通知和最终 Free。Lifecycle 只把迭代交给应用，栈回收仍由控制器执行|[运行记录](../../experiments/p24/results/after.json)、[替换](../../experiments/p24/results/swaps.json)。不保证应用一定重试|
|阶段提交与告警策略独立|Pipeline::act 仍由 try_commit 核验身份及提交结果。Thermal 检查回执匹配，系统检查不能重复取回。Edge 拒绝缺少回执的高温控制与重复控制|[主机](../../experiments/p24/results/host.json) 和两端 Mixed、Thermal、Edge。阈值及业务语义由应用保证，非资源契约自动推导|

## P25 正式路径和验收探针

|必须始终成立|正式版执行|仅验收版增加及证据|
|---|---|---|
|资源操作不得由调试选项控制|运行用 assert!、有条件拒绝及原有错误处理。保留 release、publish、claim、commit、ACK、回收及服务调用。没有切换为 debug_assert!|[宏位置审查](../../experiments/p25/results/sites.csv) 和[两种发布配置](../../experiments/p25/README.md)。显式源码检查不覆盖所有隐式 panic|
|停写前不能复用、拒收能重试、成功才能确认|Sampler 按请求号停写和确认，Edge 取消后归还写权再复用，实际背压和重试保留，退出核对空闲状态|早停、错误客户、迟到、重复 ACK 等负向操作由验收开关控制。[验收镜像](../../experiments/p25/results/acceptance.json) 与 [Full、Split 替换](../../experiments/p25/results/swaps.json)|
|告警与动作绑定，栈最后访问后才可回收|键非零、回执相符、风扇键单调、机器提交和真实回收均保持。Pipeline 提交仍受原契约控制|重复 TAKE、旧成员、提早及重复回收、固定值等探针分离。[优化构建替代输入](../../experiments/p25/results/controls.txt) 验证两版错误回执均被拒绝|
|底座、单向依赖、按需裁剪|foundation、modules、composition 未修改。新增输出使用局部定长数组，未引入 unsafe 或堆|[展开和可达行](../../experiments/p25/results/boundary.json) 20 个正式配置，敏感命中只见 tt-startup。[Miri](../../experiments/p25/results/miri.txt) 仅覆盖指定主机路径。未扩大原安全主张|

## P25 正式版跨系统对照的证据边界

|核验对象|本轮证据|结论范围|
|---|---|---|
|正式镜像与安全边界|[构建清单](../../experiments/p25-eval/results/sources.json) 及[复核脚本](../../experiments/p25-eval/audit.py)对照冻结的四份 ARM 正式 ELF。未打开 acceptance，沿用 P25 可信底座及裁剪记录|没有改生产源码、权限接口和依赖。已归档的展开与 Miri 结果只作同提交证据，未新跑。RTOS 的 C 代码和直接 MMIO 适配不属于 P25 底座|
|缓冲与交付|[分片](../../experiments/p25-eval/results/p9.json)、[逐字](../../experiments/p25-eval/results/word.json) 对照有效载荷。Gateway 每个窗口核对 32 读和 54 写，三板闭环对齐有效事件|正常负载没有观察到响应错配。外部响应一致不能证明内部租约唯一或任意替换正确。错误凭证、取消、重复交付等仍由 P25 验收探针和既有契约测试覆盖|
|栈与资源|[布局](../../experiments/p25-eval/results/layout.json) 和[重放摘要](../../experiments/p25-eval/results/summary.json) 按镜像绑定三次跟踪，区分独立峰值和、联合峰值与预留量|活动深度受输入、任务挂起和中断时点影响。没有把观测值当上界，也未缩减栈。性能差不能单独归于安全检查，不能据此推导四系统安全等级|
