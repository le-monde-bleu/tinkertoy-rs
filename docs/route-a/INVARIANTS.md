# 路线 A 安全不变量台账

2026-12-21，覆盖 [R12 机器边界](R12.md) 与 [R13 构件所有权](R13.md)。标记“编译”只指安全 Rust 类型系统实际拒绝的程序，“运行”指具体检查，“约定”仍需审计实现与调用者。这里的域是状态及其操作的归属，系统仍为单地址空间、单核、串行 IRQ。没有引入 OSTD、硬件隔离或全系统形式化证明。

| 编号和约束 | 状态所有者与执行点 | 维护方式与验证 | 仍需成立的条件 |
|---|---|---|---|
| M1 启动一次、异常不重入 | ARM board/machine.rs 的 boot、handle 和 switch.s，IA-32 machine.rs 的 setup、route 及 boot.s | 约定。启动、SVC、PIT、IRQ 和上下文恢复回归 | 中断门、优先级、初始化顺序和汇编 ABI 正确。嵌套或多核需重新论证 |
| M2 完整保存帧和有效负载属于目标栈 | src/port.rs 的 Stack，移植层处理入口、参数、输出和接收写回 | 运行。对齐、帧边界、保留头、整数回绕和同栈区间。tests/port.rs 和双平台应用 | 地址算术不证明初始化、对象身份、执行入口或借用独占 |
| M3 栈和分配器元数据只在许可期访问 | 两端机器层及共用 arena.rs | 约定与运行。生命周期六配置、分配释放、动态切换、保留策略 | 与 R12 相同，关中断区间及布局、释放调用契约仍需审计 |
| E1 用本域调度状态决定注销 | identity::Domain 私有 table 和 events，bind 移入表并新建空调度器，unregister 调用本实例 busy | 编译拒绝外部谓词 E0061、表二次移入 E0382。运行检查活动、被抢占和待处理 ID。tests/route_a.rs、tests/owners.rs | 标准表拥有独立存储。第三方后端不得通过全局状态或内部可变性共享绑定。底层独立 Registry::unregister 仍是兼容接口，不享有域保证 |
| E2 可调用操作取决于表能力 | board/assembly.rs 选择 Lookup、Replace 或 Remove，服务仅持有 Domain | 编译拒绝 Editable 注销 E0277。运行时拒绝未开放的 SVC，校验 ID、零值及入口白名单。覆盖 9 组ARM QEMU 交互 | 仅约束所选表和路由。IA-32 使用完整表，服务只开放已有调用，不能据此声称其二进制没有其他接口 |
| E3 延迟执行按当前绑定解析 | Domain::try_post、complete、complete_id 和 ARM sibling | 运行。缺失与队满分开，排队仅保存 ID。忙时允许替换，结束后同栈兄弟重新解析。两调度策略对照 | ARM 完成计划在串行异常内立即消费，旧帧引用结束前不写新兄弟帧。自定义表须保持无关条目和 idle |
| T1 等待任务的帧与缓冲区在接收期间稳定 | runtime::Workers 私有线程数组和就绪、等待队列。save_current 只改当前项，Receiver 独占可变借用 | 编译拒绝持有 Receiver 时再次修改 Workers（E0499）。运行检查队首、指针、长度与进度。tests/components.rs、tests/owners.rs | 初始任务栈不重叠且有效，机器层交给 save_current 的 SP 正确。completion 是只读快照，不能当作跨轮次授权凭证 |
| Q1 提交、完成与唤醒属于同一请求域 | request::RequestDomain 移入 Rule、Queue、Source 并私有化等待、转换和结果。Tagged 由 identity::Requests 分配域号与序号 | 编译拒绝标准队列重复移入 E0382。运行核对等待、域号与序号后接收一次。双实例交叉转发、旧通知及序号耗尽均有测试 | 只有合适的规则具备此保证。弱规则保留在实验中作为反例。新域号耗尽时 Requests 返回 None，Tagged 的默认构造会 panic |
| Q2 取消与转换终止分开，队满不覆盖旧记录 | RequestDomain::cancel、tick、restart，Sampler 负责调度器阻塞和唤醒 | 运行。逻辑取消后尚在转换则背压，队满报告是否需要唤醒。提交成功后才阻塞。取消保留最近结果，重启清空。tests/owners.rs 和 20 组矩阵 | 调用串行，提交过程中不得同步重入。绑定时源和队列为空。模型的 stop 具有约定语义。重复终态、无终态、DMA 写入和真实取消同步留到 R14 |

## 审计入口

- [编译错误码](../../results/2026-12-21-owners/negative.csv)来自对文档反例逐一直接调用 rustc，要求错误码集合与预期一致，避免因其他编译错误误判。
- [运行与资源验证](R13.md)分别记录成功、未修补 C++ 超时及修补副本。`tools/route_a/boundary.py --r13` 检查源文件清单和测量归档，不检查契约的逻辑完备性。
- 替换队列时复查 FIFO、队满、出队一次与生命周期。替换调度策略时复查可抢占关系与挂起栈。替换设备时重新检查完成标记、同步停止、排空与缓冲归还。不能只凭实现了 trait 就继承这些保证。
