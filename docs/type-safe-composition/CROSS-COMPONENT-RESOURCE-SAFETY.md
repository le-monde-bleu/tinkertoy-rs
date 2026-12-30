# 跨构件资源安全不变量与接口审查

**代码基线**　[research/type-safe-composition · 7b8b678c](https://github.com/le-monde-bleu/tinkertoy-rs/tree/7b8b678c2fada2d57e34506b3245e0f70a68d02e)，P25 综合评估归档。只审查已提交版本，不计入工作树中进行中的 P26 栈配置改动。审查范围为单核、静态有界资源、编译期独立替换。以异步请求与缓冲池为主场景，以就绪成员、任务栈实例为迁移场景。与[可信机器底座内存安全审查](FOUNDATION-MEMORY-SAFETY.md)、[安全不变量台账](INVARIANTS.md)配套阅读。

**核心问题**　替换一个能通过编译的构件后，谁还能确认它操作的是本次资源、旧访问已经结束、已接纳的值没有丢失或重复提交？

**审查结论**　P25 中可直接复用的设计是把**提议权和最终状态变更权分开**。生产者可以填充，只有获授权的写者可以封存。策略可以推荐任务，受检成员表决定候选是否有效。任务控制器可以要求退役，只有机器底座能确认保存记录失效。保护强度取决于真实接线。当前 Full、Checked、Workers 各自维护可核验的事实，普通队列、回调和自定义 Policy 仍有行为前提。不能把一个受检配方的结论推广到全部系统。

## 1. 推导方法与范围

### 1.1 从 Asterinas 借鉴什么

**【原文陈述】** Peng 等在 [Asterinas，USENIX ATC 2025，§3、图 2，印刷页 310–311](https://www.usenix.org/system/files/atc25-peng-yuke.pdf#page=5) 按资源是否影响内存安全划分权限。[§4.2–4.4，页 312–314](https://www.usenix.org/system/files/atc25-peng-yuke.pdf#page=7) 先约束页帧来源（Inv. 1），再按“保护哪类资源、隔离谁的影响”分析 CPU 状态、内存和 I/O（Inv. 2–7），最后检查注入调度和分配策略时需要由 OSTD 掌握的事实（Inv. 8–10）。例如调度策略可以提出下一任务，OSTD 仍需保证同一任务不会同时运行在两个处理器上。原论文没有提供自动枚举所有不变量的算法。

**【本文推导】** 本文把审查对象从“可能破坏机器内存安全的操作”扩展到“可能改变另一构件所依赖事实的操作”。如旧响应被当作新读数，所有读写都可能在合法数组范围内，协议仍然出错。由此需保护的还包括请求身份、就绪资格、通知位置、待提交值和回收资格。只在确实需要观察硬件或机器帧时把证明责任放在底座。

|问题|Asterinas 的参照|本项目的推导|
|---|---|---|
|要保护什么|敏感机器资源|跨调用存活的资源实例，以及他方依赖的身份、权限和阶段|
|允许替换什么|调度、分配等策略|策略、队列、存储、生产者、消费者，或整套服务|
|什么决定能否提交|能观察机器真实状态的机制|能观察相应事实的最小持有者，如池、通道所有者、成员表、底座|
|检查可以少到什么程度|在保持健全性的条件下缩小可信范围|同一受控状态能唯一推出所需事实时，才省去独立记录。未知关系保留保护或拒绝构造|

### 1.2 推导步骤

以[工程方案 §4](P1-P20.md#contracts) 已有的 S1–S3 为主轴。下面的子编号是本文的审查索引，不改变现有代码或 P18 依赖表。

1. **确定观察边界**。只在一次回调内使用的临时值、独立任务持有的写权、跨时刻可重复使用的物理槽，具有不同的寿命。
2. **列出资源和权威状态**。例如“消息已经完成”可能只表示响应已到，实际写者是否归还还要看写端证据。
3. **分开标识和权限**。把每个资源实例抽象为 `(所属域, 位置, 本代标识)`，另记操作主体和权限。这是审查记号。同步借用可由词法作用域标识，永久槽可由固定接线标识，无需统一添加字段。
4. **沿操作前后推导**。接纳前核对主体和阶段，使用中维持独占与有效期，提交后记录可见结果，拒绝时明确原值与重试权归属。对跨时间的转移还要检查旧凭证和迟到操作。
5. **定位最终裁决者**。能由所有权、借用和构造关系排除的操作优先静态排除。依赖当前实例、输入、外部完成或队列占用的操作需要动态证据。其余条件列为替换者或接线者的显式义务。
6. **用替换检验推导**。只换一个参与方，检查哪些事实仍由原裁决者建立。若连裁决者一起换掉，原结论随之失效，重新验证对外可观察的转移关系。

### 1.3 资源、权限与证据来自哪里

|资源实例|可以提出操作的构件|握有最终证据的一方|不能单独作为证据的值|
|---|---|---|---|
|一代缓冲槽|读者、传感器、填充算法|Pool 的槽状态及唯一 Writer 或 Loan|槽号、序列号、已收到的字节值|
|一个异步请求|客户、响应端、取消方|Full 的活动项、Endpoint 的等待键、对应写端归还记录|超时、响应到达、普通布尔值|
|一条待交付消息|通知实现、消费者|Full 的通知占用、阶段、待交付值和 Delivery，或 ClosedSession 的私有待提交值|队首自报、消费者曾经观察过值|
|一个就绪成员|策略和就绪存储|Checked 的域、序号、槽和顺序表，限受检路径|可重复使用的任务槽号|
|一个工作栈实例|任务控制器和调度策略|Workers 对实例的记录与底座的同步 FrameCommit 共同构成证据|任务已阻塞、已从队列移除、资源管理者自行报告已结束|
|一项逻辑分配|分配算法、任务初始化器|实际账本及其对应 Block，或具体 Heap 与 Region|裸偏移、同尺寸区间、逻辑任务已删除|

### 1.4 从安全目标推到九项检查

**目标**　在限定的执行模型下，替换一个获准接入的构件后，每一次产生可见效果的资源操作仍属于正确实例、符合访问阶段，并保全原先已接纳的责任。允许拒绝请求、隔离资源和改变策略结果。比较的是这些安全性质，不要求替换前后的调度轨迹完全相同。

设 `x` 为一次资源实例，`a` 为操作主体。按外部可以观察的三种错误反推必要条件。

|要排除的错误|缺少哪项条件时会发生|推得的义务|
|---|---|---|
|合法操作作用于错误对象|同槽复用使旧票据命中新值。即便实例正确，两个独立写者仍可能相互覆盖。即便写者唯一，被撤销的主体仍可能被选择|S1 身份与权限。检查“是哪一次”“谁持权”“此刻是否仍有资格”|
|正确对象在错误时间被交接|写者还在填充就唤醒读者。取消和完成都被接受。取消已获胜但写者还在执行，或任务已撤销但旧上下文仍可恢复|S2 生命周期与最后访问。区分“可见”“等待已结束”“旧访问已结束”|
|合法交接导致责任丢失或重复|队列先删除再被拒收会丢值。提交后允许重领会重复消费。旧确认若能清除下一代，已接纳的责任仍会丢失|S3 提交与失败恢复。检查“拒绝后谁保留”“成功后谁还能提交”“何时可结案”|

审查时在每个可见边界检查三条关系。

- `允许操作(a, x) ⇒ 匹配当前实例 ∧ 主体获授权 ∧ 当前阶段允许该动作`。
- `允许复用(x) ⇒ 该资源上的旧访问均已结束 ∧ 不会再凭旧许可恢复访问`。若原值仍待交付，还需另有受保护的持有者接手。
- 对承诺保留并支持重试的连接，`已接纳数 = 仍负有交付责任的数量 + 已成功提交数 + 已按约定撤销结案数`，按实例分类且互斥。已提交待确认只计入已提交，通知与领取许可不各算一次。对可反复调度的成员，守恒对象是当前成员集合，选择次数没有这个等式。

这样可以从初始空状态逐步检查每个动作。成功转移必须满足下一阶段的前提，失败必须能指出仍持有责任的一方。下文提供接口级论证和有界验证证据，未对所有实现做形式化归纳证明。

## 2. 不变量及其判据

以下是**应维护的性质**。S1 对应身份与权限，S2 对应生命周期与最后访问，S3 对应提交与失败恢复。第 3–5 节给出实际接口、成立条件与例外。判断均限连接的可观察提交点，内部暂态必须由唯一管理者或受控交接隔离。

|编号|必须维持的事实|最小判据|强制方式和适用范围|
|---|---|---|---|
|S1.a 实例身份|操作不得落到另一资源域、槽、客户或旧实例上|使用可复用编号时，操作要与当前活动实例对应。代次耗尽拒绝继续签发，或另有明确的隔离边界|运行时比较活对象与代次。客户来源和路由仍须可信|
|S1.b 授权与独占|同一资源同一时刻至多有一个可用的独占写权或领取许可|签发入口受控，权利不可自行构造或复制。可复制标识不能单独作为授权|私有构造、移动和短借用限制持有者。原始签发入口由接线保管|
|S1.c 有效成员|只有具备当前资格的主体可以被选择、唤醒或操作该资源|候选属于当前集合并处在允许的阶段，同一成员不重复接纳|Checked 逐次复核成员，普通 Multi 依赖队列履约|
|S2.a 发布前完整|向消费者开放或向调度器发布之前，资源已经完成相应初始化|半帧不发布，未建帧不发布，发布后的可见性有依据|长度由 Requests 或 Writer 核验，建帧由底座确认。内容正确性另验|
|S2.b 终态仲裁|同一等待项只接受一个终态，迟到结果不改变已决定的结果|受理取消与受理完成互斥。用匹配的等待项作裁决点，取消不自动释放|Endpoint 串行决议。重复使用同一业务键须另有隔离|
|S2.c 最后访问|复用前，旧写权、读借用及可恢复现场均已按该连接要求结束|当前代次的所有必要归还事实齐备。缺失证据保留占用，不能推定已结束|FrameView 用借用结束，Full 用归还状态，Workers 用机器回执。范围限各自的访问者|
|S3.a 接纳守恒|已经接纳的值或成员只能按约定转移、显式撤销或完成|容量不足、拒收和替换失败不能静默吞掉已接纳的责任。只要求保留承诺的状态，不要求所有计数位原样不动|Full 通过阶段和值保留责任，外部 Jobs 的拒绝语义须验证|
|S3.b 提交唯一|同一次逻辑交付在协议内最多成功提交一次|拒收可再试，已成功提交后不得再次交付。恢复重试时身份与有效载荷保持一致|消耗 Delivery 并检查阶段。回调的外部效果依赖业务实现|
|S3.c 确认与回收|确认或回收必须属于该实例，且同一权利最多成功消费一次|成功路径在合法提交后确认，取消路径按停写结案。旧凭证不能回收新对象|Full 和 Workers 按实例检查并消费记录。另一个后端是否最终接受须另验|

**安全与进展分开。** “最多一次”允许零次。即便写者永久持有凭证、调度器不再选择某任务、消费者持续拒收，也不能用未经确认的资源继续执行。资源最终归还、公平性、端到端恰好一次、掉电恢复与截止期都需要额外条件。本文不把丢失进展等同于违反所有权。


**与底座不变量的关系**　MS02 的独占访问和 MS03–MS06 的有效栈与恢复路径是机器接线的前提。MS09 与 S2.c 共同约束栈复用，MS10 与 S1.b、S2.c 共同约束视图寿命。它们保护同一转移的不同后果。即使数据访问始终在界内，旧请求取走新值仍违反 S1.a。上层的代次检查也无法替代 MS03 所需的栈越界写前保护。

## 3. 主场景 · 异步请求、缓冲池与消息交付

### 3.1 从实际接线看谁有权改变状态

[Sampler](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/sampler/src/main.rs#L9-L128) 的主管任务持有 `Full`，传感器任务在自己的栈上持有 `Loan` 或 `Sealed`，可以暂停。槽 0 用于两个任务间交接，槽 1 由接线内的辅助样本制造通知和消费背压。[会话路由](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/sampler/src/session.rs#L10-L46) 按机器当前槽和标记处理请求、响应及停止命令。[Edge](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/edge/src/main.rs#L11-L92) 在同一控制流程中使用两个逻辑客户，并连接处理阶段与嵌套告警。两者的客户身份来源不同，不能把 Edge 的逻辑编号理解为硬件认证。

**三个状态层次必须分开。**

|层次|回答的问题|不能据此推出的结论|
|---|---|---|
|[Pool](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/pool.rs#L17-L109) 的槽状态|谁持有这一代数据的写入或读取机会|一次应用交付已经完成|
|[Endpoint 与归还记录](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L12-L78)|响应和取消谁先被接受，生产端是否已按协议归还|通知位置已取得、消费者已经接纳|
|[Full 的阶段、active 和 notice](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L222-L315)|哪一请求还占有逻辑槽、值和通知，能否重发确认|物理设备的真实状态或业务副作用已经持久化|

物理池状态和服务阶段没有一一对应关系。以状态字中的 `k` 为一代的基数，初始 `k=0`，每代加 4，逻辑分配顺序如下。零是尚未绑定的物理状态，**首代请求号 0 合法**。

~~~text
物理槽    k+1 FREE → k+2 REQUEST → k+3 WRITING → k+4 READY → k+5 下一代 FREE
                                      ├─ abort ────────────→ k+5
                                      └─ InSlot 先经 SEALED 标记，再发布 READY

Full      Free → Writing ── cancel ──→ Cancelled ── 确认归还或中止 ──→ Free
                    └──── complete ──→ Filled ── 确认归还并取值 ──→ Pending
          Pending → Notified → Held ── 接纳 ──→ Committed ── ack ──→ Free
                              Held ── 拒收 ──→ Notified（保留原值与通知）
~~~

为避免把不同层的同名动作混在一起，以下用“封存”表示写满后消耗写权，“发布”表示数据对接收端可见，“归还”表示生产端已交回协议要求的权利，“提交”表示消费者接受。

### 3.2 按接口审查

|步骤与不变量|现有强制机制|仍须信任或单独验证的条件|
|---|---|---|
|绑定与签发 · S1.a/b|[attach、grant](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/pool.rs#L95-L116) 用原子比较交换绑定唯一接收者、将当代请求变为唯一写权。[Full::issue](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L290-L341) 只对 Free 签发。[Request](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L194-L220) 比较活槽状态字身份、槽、客户和代次|系统保管物理 Channel、Pool 和 Full，将允许的写入操作交给替换者。分库时 [Lane](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L234-L248) 固定接收端和回执的配对，物理库到逻辑槽的授权次序仍由接线指定|
|身份与耗尽 · S1.a|[Ticket 和 Receiver](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/pool.rs#L42-L65) 将可复制的请求标识与唯一的接收权分开。[request_bounded](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/pool.rs#L123-L139) 检查空闲、额度及算术上界，拒绝回绕。满代次停止签发|序列号只在本连接内解释。单独传输的响应数字仍要由可信路由绑定到正确请求。单一 `u8` 客户参数没有认证能力|
|写入与封存 · S1.b、S2.a|[Writer](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/pool.rs#L159-L183) 只追加到边界，短帧返回原写权，写满才能按值产生 Complete。[Loan](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L137-L192) 再封装为 Sealed，消耗写权后不能继续写|帧长由框架检查，字节的业务含义、采样真实性、编码顺序仍归生产者。Rust 的移动语义允许丢弃凭证，不能强制最终归还|
|取消与完成 · S2.b|[cancel 与 complete](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L342-L383) 竞争同一 Endpoint 等待项。完成需匹配活动请求、响应代次及已封存或已归还状态。取消核对客户并关闭等待|超时决策由上层发出。取消后写者仍可能继续写，不能因客户不再等待就重新签发|
|停写与归还 · S2.c|[confirm_stopped](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L384-L412) 读取受控证据。Cancelled 可在中止或归还后结案，丢弃迟到值。Filled 必须收到归还并成功取出完整帧才能转 Pending|普通服务返回成功只表明调用完成。丢失必要凭证就保留占用。现有证据限 CPU 写端，不能证明直接内存访问设备（DMA）已经停止|
|通知与领取 · S1.c、S3.a|[notify 和 claim](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L413-L436) 由 Full 持有容量为 1 的占用状态。核对候选队首和请求，Notified 才可由匹配客户领取。Held 期间保留通知|[Notices](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L249-L262) 须稳定报告其内容。替换者拒绝提供服务时可能失去进展。两个 Pending 请求间没有内建全局先来先服务保证|
|拒收与提交 · S3.a/b|[commit](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L437-L461) 消耗 Delivery。错属返回 `Err(原许可)`。业务拒收返回 `Ok(false)`，回到 Notified，下一次重新领取。成功才清通知并转 Committed|[Sampler::accept](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/apps/sampler/src/lib.rs#L12-L24) 在满或输入无效时不改原值。外部接收器也必须在返回 false 时没有不可逆副作用。任意外部 I/O 不能靠布尔值自动回滚|
|确认与复用 · S3.c|[ack_pending 与 ack](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L462-L476) 只允许当前已提交请求接受匹配客户的确认。可以查询待确认状态，成功后清活动项，旧确认不能释放下一代|应用或协议适配器负责重试。确认表明本地提交记录已经结案，不能据此认定远端执行器已经完成动作|

**为什么必须有两层“空闲”**　成功路径中 `confirm_stopped` 取值后，底层物理槽可进入下一代 FREE。Full 仍在自己的固定数组保存待提交值，逻辑槽直到 ack 才回到 Free。若只拿池的空闲状态决定下一请求是否可以占用交付记录，就无法解释拒收保留和重试。相反，仅有应用完成响应也无法证明旧写者已经归还。

### 3.3 两条最短的责任链

- **取消先到**　Sampler 发出 A → 写入一个字节后暂停 → 主管取消 A → 尚不能重新签发 → 生产端核对停止标记并消耗 Loan → 主管确认中止 → 槽可用于 B。A 的迟到响应不得完成 B。验证时还要覆盖 B 已封存的时间点，避免把“B 尚未写满”误当成代次校验有效。
- **提交被拒**　B 和 C 都已完成且确认归还 → C 取得唯一通知，B 留在 Pending → C 先提交并确认 → B 领取后遇到消费者已满 → 仍保留 B 的原值与通知 → 消费者腾出空间 → 重新领取 B 并提交 → 只确认一次。见[实际调用序列](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/sampler/src/main.rs#L61-L128)与[接收应用](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/apps/sampler/src/lib.rs#L26-L45)。

### 3.4 四种资源操作方式与合法裁剪

选择单位是**一条资源连接**。同一系统可以同时使用四种方式。编译器检查接线和能力限制，设计者仍需判断场景满足哪种前提。

|连接方式|实际实现与保护责任|可以省略的状态|使原判断失效的变化|
|---|---|---|---|
|Inline Stage|[inline](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/local.rs#L1-L5) 将局部值短借用给阶段，结果不能借用该临时值|独立写者凭证和异步归还表|允许外部操作继续访问同一资源，或向外转移处理责任|
|Closed Session|[ClosedSession](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/local.rs#L7-L42) 独占待提交值，用局部不回绕键和条件接纳保留重试责任|外借写权和独立通知队列|再开一个改变同一状态的入口，或允许外部保留写权|
|Endpoint|[串行匹配器](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L12-L42) 只允许一个等待项。标签不匹配不调用接收器，拒绝不清键|没有外借时不需要停写记录|键重复、跨连接混投、多项并发或允许响应后继续写。键唯一由[调用者](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/shared/stages/src/lib.rs#L47-L58)建立|
|Channel|[Channel、Loan 与 Full](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L137-L192) 分离写入、响应、归还和最终提交|只有选定的归还能力允许时可合并证据|增加延迟归还、改变物理分库、换掉服务所有者、引入 DMA|

[保护选择器](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/full.rs#L80-L135) 的核心依据是生产端**可表达的操作集合**。Direct + Auto 使用 InSlot，封存状态用预留值 `u32::MAX` 表示，并由代次上限排除正常状态冲突。InSlot 路径无法取得延迟确认凭证。Split + Auto 选择 Separate，`defer` 可以先发布，再由 Deferred 按值确认。即使池已 READY，也要等独立回执。默认 Split 辅助函数在一次调用内确认，真实延迟窗口另由宿主验证。

`All` 保留独立记录。`Manual<Separate>` 允许保守配置，`Manual<InSlot>` 仅给 Direct。外部不能自行实现私有 Mapping 为未知关系签发裁剪资格。Auto 没有对任意实现做语义推断。**裁剪的是重复的归还记录，身份校验、完整发布、提交与失败恢复的义务仍在。**


## 4. 两个迁移场景

### 4.1 调度器与就绪队列

资源是**一次被接纳的任务成员**。槽位可以复用，成员身份至少要能区分所属调度域和本次接纳。候选有效、队列顺序正确、任务实际获准恢复是三个不同结论。

|接口|承诺与现有强制机制|成立条件及限制|
|---|---|---|
|[Domain / Member / admit](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/scheduler/checked.rs#L5-L93) · S1.a/c|活域引用、非回绕序号和槽号共同标识成员。拒绝越界、重复、超容量、序号耗尽。接纳身份不能靠槽号重建|同一 Checked 管理其成员。失败保留已接纳成员，但可能消耗一个未发布序号，故“拒绝无副作用”只针对承诺对象|
|[choose](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/scheduler/checked.rs#L62-L72) · S1.c|策略只见成员切片，返回值必须仍属当前集合。旧成员和外域候选被拒绝|此处只核验选择，不消费成员，也不承诺每个成员最终被选中。调用树仍须把结果交给正确的执行域|
|[withdraw / rotate / change](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/scheduler/checked.rs#L94-L140) · S2.c、S3.a|先在副本修改，再用第二份快照按成员表顺序逐项观察、移除和检查最终为空。通过后才更新活动队列、顺序和长度。轮转保持成员集合|当前受检实现限单级、定长、可独立复制的队列。Rust 的 Copy 只约束复制语义，不能证明所有外部状态独立、观察稳定或无隐藏副作用|
|[Multi](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/scheduler/mod.rs#L232-L268)、[事件转换](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/scheduler/mod.rs#L296-L354) · S1.c、S3.a|Create 需 Vacant，Wake 需 Blocked，调度器更新运行成员与就绪状态|普通路径按 Ready / Fits 的行为约定使用队首和删除。没有对每次更新执行 Checked 的账本比对。不能把 Checked 的抗错误替换能力归给所有 Multi 组合|

**建议的验证判据**　对受检连接，成功接纳后恰好多一个新成员，成功撤销后恰好少一个指定成员，轮转后集合不变且顺序符合约定，候选只能来自当前集合。失败保留此前成员与顺序。对普通调度路径还要分别对照 Running、Ready、Blocked、Vacant 的转换，不能把“正在运行”机械等同于“仍在就绪队列”。

### 4.2 任务控制器、分配器与机器栈

资源是**有明确最后访问点的一次工作实例**。任务编号、账本区间、机器帧和可交还的对象不能视作同一个东西。

|接口|承诺与现有强制机制|成立条件及限制|
|---|---|---|
|[Allocator / Block](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/memory/mod.rs#L31-L117) · S1.a/b、S3.a|裸 Extent 只有范围。Block 绑定活账本，显式 free 检查所有者，拒绝返回原守卫，put 成功才清除归属|Book 负责返回足长、互斥的区间并接受合法归还。Drop 遇到拒绝会断言失败。外部 Allocate 的守卫语义、拒绝回滚和不重入仍须验证|
|[Heap / Region](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/memory/heap.rs#L93-L156) · S1.a/b|受借用字节区中的 Region 由所属堆、头部标记和占用状态核验，访问通过受限切片，释放消费 Region|这条路径管理调用者提供的存储。不能由此认定工作栈来自动态堆，或所有分配算法均通过同一守卫路径|
|[Controller](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/task/controller.rs#L36-L114) 与[任务服务](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/task.rs#L11-L52) · S2.a、S3.a|构造、初始化、Ready、接纳成功后才写入记录。只允许合法状态迁移。退役要求非运行且撤销成功，取走记录后终结|初始化失败清理由工厂和守卫承担，接纳和撤销回调须遵守拒绝语义。普通逻辑记录不带机器最后访问证明|
|[Workers::reserve / committed / publish](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/composition/src/machine/workers.rs#L12-L83) · S1.c、S2.a|仅保留空闲非主管槽，拒绝返回原对象。先 Reserved，再经真实建帧回执进入 Initialized，通过 Checked 接纳才 Published|需启用 `DEFER_WORKERS`，并将机器实例变化全交给同一控制器。接纳失败保留已初始化资源以供重试，不等于预留失败自动销毁|
|[Workers::retire / reclaim](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/composition/src/machine/workers.rs#L84-L117) 和[机器动作](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/foundation/common/port.rs#L229-L285) · S2.c、S3.c|验证成员后撤销资格，转 Retired。当前任务走 Retire，主管丢弃挂起任务走 Discard。保存记录失效的同步回执使其进入 Quiescent。仅匹配成员可取走一次对象|退役不等于回收。[FrameCommit](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/foundation/common/lib.rs#L109-L131) 只报告机器槽与是否已初始化，接线必须匹配同一控制器和本次状态。若另有外借还须等待归还。ManuallyDrop 避免控制器丢失时隐式释放仍可能活跃的资源|

[Lifecycle 现行配方](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/lifecycle/src/main.rs#L19-L81) 使用两槽、受检队列和 `u32` 关联值。[Workers 宿主用例](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/composition/src/machine/workers.rs#L120-L180) 另用分配守卫验证最后保存与复用。**回收成功意味着关联对象只交回一次**。后续若要把它归还给另一个分配后端，仍需检查该后端成功接受。这里未释放物理栈页。内核栈预算、任务栈布局、异常嵌套或后端切换代码改变时，要重新核对 ARM 与 IA-32 的恢复点和可用栈空间。真实栈空间与恢复点的前提见[底座审查 MS03–MS06、MS09](FOUNDATION-MEMORY-SAFETY.md)。

## 5. 对照实际系统配方

### 5.1 Gateway 说明相同应用为什么可以有不同保护

[调度接线](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/gateway/src/lib.rs#L4-L25) 采用三个永久读者、一个空闲任务槽、就绪和等待两条队列。三种数据路径共用[系统接线](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/gateway/src/main.rs#L26-L120)，都要求当前读者合法和接收完整。

1. **调用者来自机器**。Gateway 对照 `Context.current` 与调度器当前任务。[dispatch_rx](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/composition/src/machine.rs#L51-L75) 从当前槽构造请求，仅在接收中断或指定接纳服务成功后补读。拒绝、未知服务、普通读字和时钟不应消费输入。[Dispatcher](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/dispatcher.rs#L123-L154) 负责路由，具体调用资格在接线和服务内检查。
2. **接收器决定何时唤醒**。[Requests](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/requests.rs#L34-L135) 限定 `L=R+1`、`R>0`、`1≤N≤255`。队首必须为有效阻塞读者，字节计数由控制器持有。分片暂空继续等待，写满后先发布，再移出队首并唤醒。替换 Sink 不得控制完成时刻。正确保存字节、队首顺序和调度状态转换仍由对应实现承担。
3. **交付方式决定释放点**。逐字路径[核验读者、长度与偏移](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/requests.rs#L138-L167)，允许按索引读取整帧中的字，不承诺每个字只读一次。批量默认 [with_frame](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/pool.rs#L140-L157) 先比对活槽和 READY 代次，发布 Release 与读取 Acquire 配对。视图只有按值读字节的接口，返回类型不能依赖本次借用。同步回调正常结束才放行下一代。批量复制由 `take` 在同一作用域内取得自有数组，解析前可归还槽位。
4. **拒绝含义与 Full 不同**。输入已经交付给解析器后，解析失败也消费该帧，下一帧可以继续。这里没有“消费者拒收还保留原通知”的 API 承诺。回调不返回可能占住槽。Gateway 没有 Sampler 的独立取消、延迟归还和确认协议。

### 5.2 其他系统的保护责任

|配方与源码|受保护的关系|边界|
|---|---|---|
|[Pipeline](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/pipeline/src/main.rs) 与[共享阶段](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/shared/stages/src/lib.rs#L30-L70)|Endpoint 保留当前标签，Jobs 接纳后才消费标签。ClosedSession 忙时不先取下一项，短借用完成校准，拒收保留待提交值|Jobs 必须遵守先进先出（FIFO）和拒绝不改队列。标签由同一连接产生。消费者不能先执行不可逆动作再返回拒绝|
|[Mixed](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/mixed/src/main.rs) 与[日志连接](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/mixed/src/journal.rs#L55-L96)|同一系统混用上述三种局部关系和可选日志 Channel。日志申请失败时控制值仍待提交，封存之后仍必须等归还|关闭日志能去掉该连接，不能同时去掉采集标签、业务排队与重试|
|[Thermal](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/thermal/src/main.rs)、[Edge](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/edge/src/main.rs#L19-L92)、[告警接线](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/shared/alarm.rs#L39-L81)|父处理器发起，嵌套处理器确认，父处理器按键取回一次。Edge 把采集、背压重试、控制及告警串起来|这里的匹配是当前告警的局部关系。旧键不再复用、业务去重和实体执行器真实动作不能由通道 ACK 代保|
|[Monitor](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/monitor/src/main.rs#L57-L90) 与 [Actuator](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/systems/actuator/src/main.rs#L51-L92)|[同步分片接收](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/mod.rs#L35-L69) 只向解码器交完整帧。[Events](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/execution.rs#L115-L200) 限定深度、队列容量与活动处理器，禁止解绑活动或待处理编号。完成时按规则恢复或进入下一处理器|排队保存编号，允许更新处理函数，不能按入队时函数快照解释。忙时跳过周期是既定策略。解码拒绝会消费帧，不能声称事件永不丢失|
|[双任务通知服务](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/src/services/notification.rs#L31-L91)|等待者与通知者固定，当前任务、标签和待处理状态吻合才可阻塞或唤醒|是受限会合，不能把重复使用的短标签当作全局请求代次。替换调度器需保持失败语义|

### 5.3 设备入口的访问权限

[机器入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/foundation/common/port.rs#L154-L212) 在握手时短借用发送操作，在陷阱内把 `current` 和本次读取闭包交给 `Policy`。关闭 RX 时读取返回空。[Routed](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/composition/src/machine.rs#L9-L40) 给时钟订阅者的只是当前槽号。应用层的一般业务调用须通过[受限服务号入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/foundation/common/port.rs#L68-L92)和具体服务的调用者检查。

这里 S1.b 由独占短借用约束一次操作的使用范围，S2.c 由调用返回结束借用。它们不能限制获授权的 Policy 顺序读取多少次。直接依赖底座的任务还可调用共享 `write`，分片之间不保证消息原子性。应用只依赖业务端口、读取只交给选定接收器，属于配方和依赖边界的责任。更改设备映射、订阅或重导出时，应复核 [P13 权限验证](../../experiments/p13/README.md)。

## 6. 回查原方案的 20 项资源操作

按[原始操作表](https://github.com/le-monde-bleu/tinkertoy-rs/blob/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92/results/open-assembly/n13/contract-map.csv)逐项核对。操作表是检查覆盖的索引，不规定每个配方都实现 20 个函数。下表记录 P25 的实际语义，历史同名项有差异时单独标出。

|场景|原操作|义务|P25 的检查点、拒绝结果或差异|
|---|---|---|---|
|异步|issue|S1.a/b|Full::issue 只从 Free 签发，非空闲或耗尽不重开。物理代次可从 0 开始|
|异步|write|S1.b、S2.a|Writer 追加至 N，短帧 finish 归还写权。历史单字节数值约束转交具体业务|
|异步|cancel|S2.b|关闭匹配等待项，不能第二次获胜，不自动交还槽|
|异步|stop|S2.c|区分请求停止、消耗写权和 confirm_stopped。无归还事实保持占用|
|异步|give|S1.b、S2.c|give 消耗封存权，Split 可先发布再确认。丢失回执不认作成功|
|异步|fifo|S3.a|Gateway 等待队列与 Pipeline 的 Jobs 各自承担顺序。Full 只维护单项通知占用|
|异步|notice|S1.a、S3.a|队满或候选不匹配不清 Pending，Notified 和 Held 期间同一通知仍占位|
|异步|ready|S2.a/c|池中可读、逻辑待通知、消费者可领取分开判断。取消后按归还结案|
|异步|pool|S1.a/b、S3.a|物理槽凭当代票据交付，逻辑值可继续保留，拒绝不放行错误代次|
|异步|commit|S3.a/b|错属返回原许可，业务拒绝保留值并重新领取，成功才清通知|
|异步|ack|S3.c|本地请求已提交且客户匹配才能确认。原表中的业务目标和字节校验另由应用承担|
|就绪|admit|S1.a/c|Checked 检查空位、容量、序号和队列副本。普通 Create / Wake 另查状态|
|就绪|choose|S1.c|Checked 拒绝非成员，不承诺旧实现的自动回退选择|
|就绪|withdraw|S2.c、S3.a|匹配当前成员才允许删除，副本验收失败不提交成员表|
|就绪|rotate|S1.c、S3.a|同一成员重新排至尾部，验证后的成员集合不变。普通 Multi 另依赖队列实现|
|栈|reserve|S1.a/b|Workers 占非主管空槽，拒绝返还对象。真实栈布局由底座负责，逻辑区间互斥依赖账本|
|栈|publish|S2.a、S3.a|建帧回执和接纳成功后才发布。失败保留已初始化实例供重试|
|栈|save|S2.c|底座持有当前与恢复位置，检查目标窗口。不能把观察槽号当作保存结束|
|栈|retire|S1.c、S2.c|撤销匹配成员，等待活动退出或挂起记录丢弃。逻辑任务删除另有前提|
|栈|reclaim|S2.c、S3.c|仅回收已静止匹配实例，重复取回失败。再交还给后端是独立操作|


## 7. 证据能支持多强的结论

本文做源码审查与归档复核，未重跑实验。历史阶段的结果按当时版本引用。不同测试回答不同问题，不能把通过数简单相加。

|证据与覆盖的不变量|已观察到的结果|不能推出什么|
|---|---|---|
|[P11 反例和强对照](../../experiments/p11/README.md) · S1.a、S1.c、S2.a/c|旧实验 E1 夹具在复用槽后用旧编号取到新值。只换合法的单字节接收器，唤醒点从第 32 B 提前到第 1 B。忽略删除的队列仍返回旧候选，过早报告撤销成功使终结早于模拟保存结束|后两例有意违反行为假设，未观察到真实栈提前释放。集中式与手写局部协议也能满足该有限对照。实验支持接口需要表达或检查这些事实，不能据此认定只有一种合理实现|
|[P20 权限编译](../../experiments/p20/results/rights.json)、[P22 交付编译](../../experiments/p22-delivery/results/compile.json) · S1.b、S2.c|前者 8 正 41 负，后者 1 正 5 负。覆盖借用不能逃逸、凭证不可自行构造、受限选择、视图存活时不能再次预留等|能够编译的实现是否按顺序操作、是否忠实履行回调语义仍要审查|
|[P16 双表示对照](../../experiments/p16/README.md)、[模型记录](../../experiments/p16/results/model.txt) · S1–S3|两种归还表示各覆盖单槽 55、双槽 2,989 个状态，每种合计 78,429 条转移，模型与实现无差异|每槽两代、每帧 1 B、单项通知。P25 [模型入口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/tests/full_model.rs#L239-L277) 的 13 个动作只针对 Full，默认使用 Separate。不能把它计作 20 项操作的穷尽证明。延迟归还另看[定向用例](https://github.com/le-monde-bleu/tinkertoy-rs/blob/7b8b678c2fada2d57e34506b3245e0f70a68d02e/modules/tests/selection.rs#L14-L41)|
|[P18 替换设计](../../experiments/p18/README.md)、[P20 复验](../../experiments/p20/results/replacement.json) · S1–S3|对生产者、存储、通知、消费者和整服务分别替换。全量 50 对、按依赖 30 对、人工 29 对。两种选择均覆盖 5 个注入故障和 18 个失败对。删掉一条依赖后漏掉 pressure|只说明已知依赖可以缩小复验集合。依赖由人维护，不能证明它总是完备，或比有经验的人工选择更省工|
|[P25 宿主清单](../../experiments/p25/results/host.json)、[定向 Miri](../../experiments/p25/results/miri.txt)|宿主 77 项，含跨域、耗尽、短帧取消、丢失写权、拒绝后成员顺序、缺回执和最后保存。Miri 13 项，集中在接收、视图、发布与事件路径|Miri 没有执行该版完整状态枚举和目标机切换汇编，不能证明所有交错或外部设备行为|
|[P25 发布配方](../../experiments/p25/results/release.json)、[验收探针](../../experiments/p25/results/acceptance.json)、[替换配方](../../experiments/p25/results/swaps.json)|ARM 与 IA-32 合计分别有 20、10、14 条记录。可核对指定输入、回执和替换后的配方行为|发布路径与验收额外探针分开。确定性采样、QEMU 回执不能替代真实传感器停写证明或任意系统接线的保证|

## 8. 剩余信任、改进优先级及重验条件

### 8.1 哪些问题值得优先解决

以下是建议，尚未计入现有保证。优先收紧能改变他方资源事实的入口，保留小型配方已经成立的局部证明。

|优先级与问题|目前必须信任的前提|最小改进与验收判据|
|---|---|---|
|高 · 身份来源和分库映射 S1.a/b|保管 Pool、Channel、Full 的系统接线正确解释当前槽、逻辑客户和物理库次序。公开的原始标量不具备认证能力|按连接封装签发入口，给替换者传本次 Loan 或短借用。分库用一个绑定表同时产生两端映射。用同型双库、相同代次、交换槽位和错误客户检查拒绝后原请求仍可完成。部分 attach 失败须显式放弃该组绑定，不能假定自动回滚|
|高 · 就绪存储和失败原子性 S1.c、S3.a|普通 Multi、Gateway 等待队列和 Jobs 正确删除、保持顺序、拒绝不留副作用。Checked 需要独立快照|对新增的不受信任队列，能满足单级边界时复用 Checked。其余用参考顺序对照入队、删除、轮转和拒绝。把错误队首与有效但顺序错误的队首分开测。若允许共享可变存储，应改由所有者保存权威顺序，不能只要求 Copy|
|高 · 栈回执归属 S2.c、S3.c|同一机器控制器同步接收本次 FrameCommit，使用真实 current，没有替代路径重启活动槽|保持一个底座实例对应一个 Workers 和一个回执入口。验证缺回执、错槽、重复退役均不能回收。若支持多控制器或异步转发，再给回执绑定域和实例代次，补同槽跨代拒绝测试|
|中 · 写权或许可丢失 S2.b/c、S3.a|持有者最终交回 Loan、Sealed、Deferred 或 Delivery。丢失时隔离可保安全，容量会减少|按连接暴露只读占用原因，明确耗尽和重建策略。验证丢失时槽不可复用、独立槽在不共享阻塞点时可继续。丢失 Held 会占住唯一通知，不能承诺其他请求都能交付。禁止用超时强制解锁|
|中 · 外部提交 S3.b/c|回调拒绝时没有不可逆副作用，成功值代表真实接纳。正常返回且不重入同一状态|区分本地接纳和物理动作。接入不可逆设备时再引入稳定命令标识与接收端去重，按需要保存结果。验证已执行但回执丢失时重试不会重复动作|
|扩展前置 · 新写端 S2.a/c|当前仅 CPU 持有受控写权，底座的串行陷阱、有效栈窗口和设备访问规则成立|若引入 DMA 或多核，重新定义谁证明最后访问、可见性与撤销完成。未建立设备级证据前不开放该类复用。不能把 Split 的软件确认直接解释为硬件停写|

### 8.2 替换后如何缩小复验范围

沿用 [P18 依赖表](../../experiments/p18/ledger.json) 的“替换项 → 变化事实 → 受影响义务 → 用例”。已有的 `S1.key/slot/payload` 分别关乎身份、位置与数据，`S2.writer` 关乎写端，`S3.notice/commit/retry` 关乎通知、提交与重试。它们比第 2 节更贴近具体实验。例如修改字节编码会同时影响身份所绑定的载荷与完整发布。该表尚未覆盖所有配方和迁移场景。

1. **只替换提供者**。例如更换填充算法，保留私有签发与封存入口。重看载荷、边界、取消及归还，复用未变的队列和栈证据。
2. **替换关系或裁决者**。Direct 改 Split 需要补延迟和丢回执。更换 Full 本身时，需要重建从签发、取消、交付到确认的整个对外协议证据。更换底座或恢复路径需重验最后保存与两端机器执行。
3. **遇到未知变化**。对受影响的完整连接退回全量验证。不要以某个测试曾通过为由裁剪运行时检查。Auto 的静态能力选择和实验用例选择解决的是不同问题。

共性目前集中在**实例、权限、最后访问和提交判据**。状态落实在能观察事实的持有者。让 Pool 保管写权、Checked 保管成员、底座出具机器回执，可以避免再维护一份全局状态。只有多个独立使用者的身份、转移和失败语义一致时，才值得提取共享实现。

**可支持的研究结论**　在选定的单核有界连接中，只要资源所有者、机器底座和接线维持列明的前提，替换构件只能通过受限接口影响这些资源，框架可以静态排除部分非法操作，并对剩余的实例匹配、最后访问和提交顺序作动态裁决。对于仍接受行为承诺的接口，结论还依赖提供者履约。当前证据不足以保证任意 Safe Rust 替换、任意硬件或任意系统组合都满足全部九项性质。
