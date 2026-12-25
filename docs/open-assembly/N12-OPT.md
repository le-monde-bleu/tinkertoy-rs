# N12 补充实验　永久任务的资源开销与按需裁剪

[追踪](TRACKING.md) · [安全不变量](INVARIANTS.md) · [原 N12](N12.md) · [归档](../../results/open-assembly/n12-opt/) · [原始数据表](../../results/open-assembly/n12-opt/sizes.csv) · [逐组消融](../../results/open-assembly/n12-opt/attribution.json)

基线为 [f809a80](https://github.com/le-monde-bleu/tinkertoy-rs/commit/f809a80a3eaf96e9da30ca8130940dc2b377eef4)。本轮限定为单核、一个采样任务和可选的永久告警任务。任务数、栈槽和服务关系在编译时已知。目标是保留相同告警、应答、调度顺序和拒绝行为，同时省去该配置用不到的通用机制。N13 的异步资源契约迁移尚未开始。

## 如何选择

在 [水位示例](../../examples/n12/level) 执行下列命令。目标可换为 i686-unknown-linux-gnu。应用组装和构建只用 Rust 与 Cargo。

```powershell
cargo build --release --frozen --target thumbv7m-none-eabi
cargo build --release --frozen --target thumbv7m-none-eabi --features threads
cargo build --release --frozen --target thumbv7m-none-eabi --features clock,stats
cargo build --release --frozen --target thumbv7m-none-eabi --features lifecycle,coop
```

|选择|实际执行关系|裁剪边界|
|---|---|---|
|无特性|单事件循环|不生成工作任务和第二个栈槽|
|threads|提交时唤醒并立即切换到固定工作任务|不创建逻辑任务、不分配逻辑栈、不维护通用就绪队列|
|coop 或 clock|提交先唤醒，再由让出服务或定时中断切换|按编译特性选择其一，两者同时选择会编译失败|
|叠加 stats|只在确认时更新计数|关闭时省去等待标志和计数器|
|lifecycle|启用 N11 通用任务创建、队列、阻塞、唤醒和逻辑栈记账，可叠加 coop、clock 二者之一及 stats|需要通用生命周期时显式选择，仍使用永久物理栈|

**配置迁移**　N12 原来的 threads、coop、clock 在本版默认使用永久任务。希望保留原逻辑创建和回调过程的应用应加 lifecycle。立即切换只等价于本应用的固定高优先级唤醒。固定模式不能表达运行时优先级变化、任意任务数、创建失败恢复或回收复用，也不会自动识别其他应用能否安全裁剪。

## 设计和信任边界

- [Router](../../components/dispatch/src/lib.rs) 已维护物理任务就绪位图。现在向 Mapper 提供只读的 Context::peer()，内容是本次操作成功时对端是否就绪及其编号。Local 仍禁止切换。最终通过钩子后的候选检查才提交就绪位图。下游没有新增写权限。
- [永久调度](../../examples/n12/level/application/src/tasks.rs) 使用这一视图。提交后可立即切换，协作模式等让出，时钟模式只在采样任务运行且告警已就绪时切换。确认时挂起自己并恢复对端。工作任务执行期间再次到来的 Tick 不反向抢占。通用版本在 [dynamic.rs](../../examples/n12/level/application/src/dynamic.rs) 使用独立逻辑调度器。两者共享 [服务、业务与入口](../../examples/n12/level/application/src/lib.rs)。
- [机器端口](../../assembly/port.rs) 原先在 ARM 启动时用 Heap 在静态数组中顺序分配一至两个 1024 字节栈。现按已有 machine::base(id) 加栈长直接构造栈顶。保留每槽前 16 字节间隔，步长 1040，避免破坏 frame_valid、payload、slot 与测量工具共用的边界。静态栈区保留量不变。IA-32 已采用固定栈顶，逻辑不变。原硬件移植文件未改动。
- 服务号检查、调用者权限、中断绑定、重复唤醒拒绝、最后一个任务不得挂起、注入后目标检查、当前帧和恢复帧验证均保留。没有借用历史证据授权省略保护。具体前提及反例见台账。

## 资源归因

单位为字节。ARM 按顺序列 Flash、静态 RAM、MSP 水位、单任务水位最大值、执行轨迹的活动栈联合峰值。静态 RAM 不含保留栈。IA-32 列 PT_LOAD 文件量与加载量，加载量含代码、数据及保留空间。水位与联合峰值是两种测量，不能相加。

|抢占配置|ARM Flash|静态|MSP|任务|联合|IA 文件|IA 加载|
|---|---:|---:|---:|---:|---:|---:|---:|
|old 原 N12|10060|152|488|192|472|15605|50701|
|pool 仅把原 FreeList 换为两个 Fast 定长块|9128|136|456|192|472|15034|50114|
|open 永久任务，保留原 ARM 启动分配|3787|32|112|192|376|5379|40367|
|fixed 最终永久任务|3194|32|64|192|376|5379|40367|
|fixed 中显式选 lifecycle|9648|152|456|192|472|15601|50705|

1. 只更换逻辑栈分配算法可节省 932 / 571 字节文件量。pool 是单独的实验支路，仍承担任务控制器、队列和逻辑生命周期成本。
2. 按 old → open → fixed 分解，永久任务路径及其适配先节省 ARM 6273、IA-32 10226 字节。直接计算物理栈顶进一步节省 ARM 593 字节和 48 字节 MSP 水位。最终比原版减少 ARM Flash 68.25%、IA-32 文件量 65.53%。ARM 联合峰值降低 20.34%，任务自身水位未降低。
3. 在最终源码内只改变 lifecycle 选择，永久任务节省 ARM 6454、IA-32 10222 字节。该差异涵盖逻辑创建、就绪队列、调度控制和分配器整体。两种分解有关联，不叠加。保留通用路径的 IA-32 加载量比原版增加 4，文件量减少 4，数据与对齐开销仍存在。
4. IA-32 抢占版 .text 从 12213 降至 3867，.rodata 从 3332 降至 1452，.data 保持 60，.bss 从 35092 降至 34976。加载量下降 10334，其中 BSS 只减少 116。不能把全部加载差值当成节约的可写 RAM。
5. 同一启动分配下试验编译期服务索引。按值使用索引在 ARM 八个配置中增加 382–434 字节，以只读引用使用仍增加 4–36。IA-32 引用方案变化 −68 至 +24。保留原静态表与线性查找，不引入额外查找表或特殊服务号分支。试验不含时延测量，不能据此判断查找速度。

|旧配置 → 新配置|ARM Flash|IA-32 文件量|ARM 联合峰值|
|---|---:|---:|---:|
|事件|2676 → 2144|4104 → 3928|168 → 168|
|事件加统计|2800 → 2314|4392 → 4376|160 → 160|
|抢占加统计|10104 → 3260|15669 → 5475|472 → 376|
|协作|10020 → 3241|15527 → 5407|456 → 376|
|定时|10040 → 3181|15575 → 5311|456 → 392|

[全部差值](../../results/open-assembly/n12-opt/deltas.json) 覆盖两端各八种配置。双任务 ARM 仍保留 2080 字节栈区；单事件仍保留 1040。N11 固定轮换的 2373 / 2971 字节镜像没有同等的开放服务分派与权限语义，不作为本轮优化分母。

## 代码规模与复杂度

|N9 冻结口径|优化前|优化后|
|---|---:|---:|
|框架有效行|10150|10157|
|运行时有效行|9414|9421|
|公共 Trait / 宏|58 / 20|58 / 20|
|框架依赖边 / 构建脚本|16 / 4|16 / 4|
|unsafe 行 / 内联汇编行 / 独立汇编行|50 / 16 / 270|50 / 16 / 270|
|水位应用生产代码|259|295|
|应用测试 / 本轮端口专项测试|91 / 0|140 / 123|

[预算](../../results/open-assembly/n12-opt/budget.json) 中共享端口 +2，路由库 +5。公共方法新增一个。框架比 N9 增加 681 行（7.19%），距上限还有 266 行。运行时零净增目标仍未满足。没有新增业务名分派、重复路由登记或公共层到示例的依赖。下游增加一个选择开关和两种调度实现的维护成本。[复杂度记录](../../results/open-assembly/n12-opt/complexity.json) 统计生产代码中以 #[cfg( 开头的条件编译点，下游增加 11 处，公共端口与分派库不变。[Cargo 依赖树](../../results/open-assembly/n12-opt/dependencies.json) 显示此应用永久配置连同根包为六个包，通用配置为七个。依赖树、独立包构建产物和 ELF 符号共同检查裁剪，不能仅据符号缺失判断。

## 验证与复核

[镜像脚本](../../tools/n12/images.py) 每端构建 62 个镜像，包含 N11 固定与手写对照 4+2，原 N12 8，定长池 2，按值和引用索引各 8，保留原启动分配与最终版各 15。原 N12 从 Git 提取重新构建，16 个镜像均匹配原尺寸及串口序列。临时绝对路径和镜像摘要有变化，没有宣称逐字节相同。

- ARM 重放原始轨迹，验证每个样本的异常与恢复栈。时钟版本按 SysTick、SVC 切换；其他双任务按 SVC、SVC 切换。IA-32 校验输出时的保存帧和应答，不报告 IA-32 活动栈。模拟器为 QEMU 与 v86，无实板测量。
- 两端各 258 样本回绕，11 项非法组合编译拒绝，运行时验证未知服务、非法目标和调用者越权。对每端额外服务 44 的实际返回值也做检查。
- 水位应用 14 种配置，主机和 Miri 各 70 项。另有 [三项端口测试](../../components/dispatch/tests/permanent.rs)，检查一至两个栈的偏移与逐字节边界、72 组候选与就绪状态、完整 u8 服务号域。端口测试使用主机模型，不执行裸机中断汇编。
- [兼容差值](../../results/open-assembly/n12-opt/compatibility-deltas.json) 中 N11 七个 ARM 组合各节省 316–320 字节 Flash，MSP 水位下降 64。N10 外部应用 ARM Flash 减少 548，MSP 水位下降 56。两组 IA-32 尺寸保持原值。旧 N11 及 N10 的保护和功能检查保留。

复核路径敏感性时，N4 的 buddy_heap 和 retain 在本轮随机目录下 ARM Flash 均为 16926，固定原路径后均为 16922。IA-32 对应文件量均为 26909。完整归档核对另发现 IA-32 的 heap、retain-free 和六种 sparse 配方在随机路径下文件量各少 5 字节，加载量变化 +3 或 −13。路径工具现在按原始观测追加所有尺寸不匹配的 N4 配方，逐一复核开发包输入、原配方和串口序列。固定目录重建的 12 个摘要全部匹配，[路径对照](../../results/open-assembly/n12-opt/paths.json) 保留两次结果。未将波动作为优化收益。

[完整回归](../../results/open-assembly/n12-opt/regression/) 的 38 个作业均以 0 退出。A 从 R36 重新检出并核对 19 项依赖。C 复用兼容目录与 Cargo 缓存，核对 836 个共用生产文件。历史 18 组 59 条命令、N3/N4 的 188 个镜像、N5 的 112 个镜像、N6 的 174 次启动、582 项义务、126 项失效检查和 280 次单元执行均通过。N7 复核 238 条候选映射、26 次启动、10 个拒绝构建及 2 个编译拒绝。另有 N9、N10、N11 兼容重放。历史与 N6/N7 的 68 项 Miri 身份与基线一致，N11 的 51 项 Miri 另计。沿用 N12 回归范围，没有重复 N8 独立干净重建。

### 命令

在本分支根目录执行 `python -B tools/n12/verify.py` 只读复核。原 N12 的实验工具和归档在 f809a80 核验。复现实验需保留 f809a80 与 ff44026 历史，使用 [N12 工具链及双目录准备流程](N12.md)。下面写入归档的命令只用于实验副本。A 为新建 R36 副本，C 为复用编译缓存的兼容目录；需先重新生成各自退出记录，不能沿用历史标记。

```powershell
$env:TT_REPLAY_OUT='results/open-assembly/n12-opt'
./tools/n11/test.ps1
python -B tools/n11/images.py arm open
python -B tools/n11/images.py ia32 open
python -B tools/n11/prior.py
./tools/n12/test.ps1
./tools/n12/windows.ps1
python -B tools/n12/images.py arm
python -B tools/n12/images.py ia32
python -B tools/n11/path_control.py ../tinkertoy-rs-10work "$HOME/N4 arm 681377c" "$HOME/N4 ia32 a38948a"
python -B tools/n11/collect.py ../tinkertoy-rs-12opt ../tinkertoy-rs-10work
python -B tools/n12/verify.py --record
python -B tools/n12/verify.py
```

Python、PowerShell 与 Node 用于测试和观测。下游固件在离线、无 Python 的 Cargo 环境中构建。
