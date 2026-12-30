# 类型安全组装 · 开发追踪

[工程方案](P1-P20.md) · [十类 Module 覆盖清单](coverage.csv) · [安全不变量](INVARIANTS.md) · [基线记录](../../experiments/p1/baseline.json)

每阶段记录目标、代码入口、关键设计、放弃的方案及理由、对应的可证伪预期、实际验证和剩余风险。后续试验只追加关联用例或证据，不复制历史矩阵。

## P1　冻结基线与建立干净工程

分支 `research/type-safe-composition`。方案版本 [8af8b1e8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/8af8b1e840bd644ef50df28c62074d4bf69bed17)。冻结 [N30 b8a2b0b8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92) 为迁移参照。归档内部的干净重建使用 N29 的 `8db54a30`。P10 才冻结新工程的功能基线 A，P1 空壳不能用于声称内核开销下降。

### 工程入口与设计取舍

1. **让 Cargo 从空的依赖图开始。** 根 [Cargo.toml](../../Cargo.toml) 改为虚拟工作区，去掉根 package 后旧 `src/lib.rs`、根 tests 和 examples 不再被 Cargo 自动发现。唯一依赖是 `tt-smoke → tt-modules`。旧源码保留作逐项迁移材料。依赖旧根包的历史应用请在 N30 独立检出构建。P2 再添加 foundation，不预建没有实现的 crate。
2. **把 N30 Gateway 的长度约定移到调用边界。** N30 的 `Gateway::handle` 接收 32 和 64 字节的数组，调用方检查返回长度。新 [Process<IN, OUT>](../../modules/src/services/mod.rs) 保留该接口形状，用常量参数表达容量，去掉角色名。`invoke` 仅返回输出借用中的有效前缀，调用者无需重复切片检查。它不能防止提供者写错内容。只接受同步处理，不在 P1 引入通道、生命周期框架或全局注册表。
3. **用一个字节排除硬编码。** [smoke](../../systems/smoke/src/lib.rs) 选择 `Process<1,1>`。回显实现和故意报告长度 2 的实现共用同一调用点。这个例子验证静态接线和越界长度拒绝，不计入完整 Module 替换。
4. **用两种独立检查验证隔离。** `cargo metadata` 能发现新增包和依赖边，但看不出 `include!` 或相对路径读取旧源码。将两份根文件、两份包清单和三个 Rust 源文件复制到临时目录，使用新的 target、禁用增量、离线冻结构建，检验这七个文件足够。核验脚本在实验目录，Cargo 不调用 Python。
5. **避免抽象层堆叠。** [覆盖清单](coverage.csv) 顺序对应方案 §3.3 与 §7.4，列出最小接口、可换构件、需要公开的构建块、所有者、底座原语、正反例与裁剪对象。P4 先处理控制器固定的任务外形，P6 再处理具体分配器耦合。P2 和 P7 共用真实切换路径，禁止为三个跨层 Module 复制机器帧。

### 固定环境与可复核范围

- 宿主 Windows x86-64 MSVC，rustc 与 Cargo 1.82.0。release 固定 `opt-level="s"`、LTO、单代码生成单元与 `panic="abort"`。编译器完整版本、七项输入摘要、依赖图及 N30 文件哈希见 [baseline.json](../../experiments/p1/baseline.json)。
- 两个目标为 `thumbv7m-none-eabi` 和 `i686-unknown-linux-gnu`。P1 只产出 rlib。P2 链接参照固定提交中的 `assembly/link.rs` 和 `examples/n15/.cargo/config.toml`。ARM 用 `--cfg=tt_board_arm` 与 `-Tboard.ld`，IA-32 用 `--cfg=tt_board_ia32 -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld` 与 `-Tplatforms/ia32/link.ld`。迁移路径时保留参数语义。
- ARM LM3S811 的 QEMU 9.2.4 和 IA-32 的 v86 0.5.494 复用同级共享工具链。独立清点 `tinkertoy-toolchains` 下两个版本目录，逐项对照各自的 `.sha256.json`，分别 248 和 12 个文件匹配。[本机快照](../../experiments/p1/local-tools.json) 记录清单摘要和差异，属于一次性读数，不是运行库依赖。
- `tinkertoy-rs-open/target` 的 QEMU 主程序、SeaBIOS 和包锁匹配 N30。`trace/sp.dll` 摘要不同，`meter30/meter.dll` 缺失。未改动共享环境。两者只用于后续测量，测量前须按固定源码 `tools/trace_sp.rs`、`tools/n30/meter.py` 独立重建并校准，不能将当前插件当成原测量环境。P1 没有使用插件或模拟器。

### 验证与问题定位

|核对项|结果|
|---|---|
|固定 Git 对象及归档|外层 13 项、内层 1,339 项 SHA-256 通过。历史链接与工具链信息单列。未重跑 N30 负载|
|工作区|两个本地库、一条边、零外部包。锁文件和允许的构建输入已固定|
|隔离构建|两个目标分别通过 release 构建。主机一个测试覆盖正常与越界两条路径。格式检查通过|
|复核器|首次记录后复读发现目标元组与 JSON 数组类型不同。统一列表表示后按同一记录做精确比较|

|N30 统计口径|文件|代码行|函数|分支|循环|
|---|---:|---:|---:|---:|---:|
|框架|64|8,370|789|452|38|
|含应用与接线|87|9,262|847|526|47|
|可信底座 Rust 子集|5|840|77|48|5|

统计沿用 N20 文件集合、N21 增量和原始 `metrics`，逐项与 N30 的三组统计核对。底座子集有 45 行 unsafe 和 9 行汇编宏计数，不能当完整可信基。初次直接读取 Windows 工作树得到 8,436 行。原脚本按 LF 查找测试模块边界，CRLF 会多计 66 行。现在读取固定提交并统一源码行尾，二进制归档直接按原字节核验。

### 复核方法

在 P1 版本根目录执行。普通开发构建只需第一条命令。完整复核需要包含 N30 的 Git 历史、Python 3、Rust 1.82.0、宿主链接器及两个已安装的 Rust 目标。

```powershell
cargo build --workspace --frozen --release
cargo fmt --all -- --check
python -B experiments/p1/verify.py
```

[核验器](../../experiments/p1/verify.py) 复读固定归档和 P1 记录，构建目录自动释放。复核绑定 P1 的输入和宿主环境，后续阶段修改工作区后应从 P1 提交独立复核。无底座、上下文切换或异步资源实现变化，按方案不启动 Miri、整机回归、资源测量与历史组合矩阵。下一步 P2 接入可信机器底座并核验两端启动和陷阱往返。

## P2　轻量机器底座与两端启动

**结果**　基于 [P1 · 727a3749](https://github.com/le-monde-bleu/tinkertoy-rs/commit/727a37494fc4df7d32d99072f34d17570c01f41e) 接入一个永久任务。ARM QEMU 与 IA-32 v86 均从各自的启动汇编进入同一个 Safe Rust 入口，完成陷阱、原调用者返回、未知请求拒绝和随后的成功调用。见[验证程序](../../experiments/p2/check.mjs)、[六个主机用例与四个镜像回执](../../experiments/p2/results.json)。

### 从 N30 移入的实现

|原位置|当前入口|设计选择|
|---|---|---|
|`assembly/src/lib.rs`、`assembly/port.rs`|[公共状态](../../foundation/common/lib.rs)、[机器入口](../../foundation/common/port.rs)|沿用包名 `tt-startup` 和 `install!`，保留一份状态和一条机器入口。删除包内独立 workspace 声明，让根工作区管理版本。旧 `assembly/entry.rs` 是历史配方，不参与构建|
|`assembly/arm.rs`、`platforms/arm/board/switch.s`、`board.ld`|[ARM 后端](../../foundation/arm/mod.rs)|Cortex-M3，硬件异常帧加手工保存的 r4–r11，内核 MSP 与任务 PSP 分开。链接器保留 2 KiB MSP 空间|
|`assembly/ia32.rs`、`platforms/ia32/{boot.s,pc.rs,link.ld}`|[IA-32 后端](../../foundation/ia32/mod.rs)|Multiboot、GDT、IDT、异常向量及端口配置，`pushad/popad` 和 `iretd` 恢复。两端汇编、链接脚本及 pc.rs 按 LF 归一化后与 N30 相同|
|`assembly/link.rs`、`examples/n15/.cargo/config.toml`|[链接配置](../../foundation/link.rs)、[目标参数](../../.cargo/config.toml)|保留目标和参数检查。系统只选择 boot 或 probe，链接脚本由目标确定。两个后端在编译时互斥|
|新系统配方|[smoke 任务](../../systems/smoke/src/main.rs)|复用 P1 同步回显结果作为调用参数的一部分。关闭 TIMER、RX 和工作任务。用最小回调检查服务语义，不引入具体调度器或业务服务表|

### 关键设计与工程巧思

- **把反向控制流变成显式参数。** 系统把 `Driver` 和任务数 1 传入 `install!`。底座经 `Policy<1>` 回调，只接受 `Action::Run` 的任务序号和结果。依赖图是 `tt-smoke → tt-startup + tt-modules`，底座与功能库各自零 Cargo 依赖。上层源码不含 unsafe，底座宏生成的静态存储与 ABI 桥仍计入可信范围。链接脚本与汇编同样需要审计。
- **一个布局同时决定预留和合法性。** `Layout` 从静态大小计算前缀和，同一来源生成 `Arena` 长度、初始栈顶和每次异常的 `Window`。本例 ARM 为 1024 B 任务栈加 16 B 前缀，IA-32 为 4096 B 任务栈。两端对齐与真实帧大小分别由后端定义。这是配置值，不能当作活动栈实测值。
- **先核验目标再提交。** `Machine::interrupt` 先验证被中断的栈指针，解码后才调用策略。`Frames::select` 对不同槽先验证已保存的目标，成功后才修改当前槽和保存位置。同槽复用入口已验证的当前指针。主机测试检查错误目标不会部分提交。两端本轮只验证同槽往返。
- **让错误的返回值难以蒙混通过。** 16 号请求把输入循环左移 8 位。使用两个不对称输入，在中间穿插未知的 17 号请求，预期依次为 `0x24564213`、`u32::MAX`、`0xadbeefde`。若代码直接返回输入、复用上一次结果或无法从拒绝路径恢复，串口无法到达成功标记。服务号仅属于 smoke 配方。
- **把寄存器观测放在陷阱指令旁。** `probe` 启用底座 `register-probe` 特性，给 ARM r4 或 IA-32 EDI 写入 `0x51ab724d`，使用 `inout` 取回真实值，逐次核对。额外运行普通 boot 镜像，避免仅测试插桩路径。这只抽查一个被保存寄存器及返回寄存器，不证明所有寄存器或异步抢占正确。

### 问题与修复

1. 迁入根工作区后两端都报告 `missing linker script`。`file!()` 含工作区相对路径，而构建脚本在包目录运行。改用 `include_str!` 在编译时定位对应文件，按目标把原文写入本次 Cargo 的 `OUT_DIR/machine.ld`。不依赖用户工作目录，不生成 Rust 代码。
2. Windows 下 QEMU 无法直接打开含中文目录的绝对 ELF 路径。让子进程在镜像目录启动，只传文件名。v86 安装包版本实际带 `+g3d290f2`，验证器核对完整版本，同时按 P1 记录检查包锁、BIOS 与 QEMU 摘要。
3. 公共 `Window` 的零对齐参数可导致取模异常，零长帧也可被误认为有效。现要求帧非空且对齐为二的幂。主机新增非法对齐、空帧、窗口过小、窗口末端和参数末端溢出测试。实际后端参数均为合法常量。

### 最小复现与证据边界

在根目录用 Rust 1.82.0 和 P1 的两个已安装目标运行。前两条只构建正常镜像。最后一条执行完整 P2 检查，内部已包含构建步骤，可单独执行。Node 仅为验证驱动及 v86 宿主。参数为提供 QEMU、SeaBIOS 和 v86 的目录，可换成本机同布局工具链。脚本不读取旧源码或旧 ELF。

```powershell
cargo build --frozen --release -p tt-smoke --bin p2 --features boot --target thumbv7m-none-eabi
cargo build --frozen --release -p tt-smoke --bin p2 --features boot --target i686-unknown-linux-gnu
node experiments/p2/check.mjs ../tinkertoy-rs-open/target
```

- 格式检查通过。主机六例通过，涵盖 P1 应用、帧窗口、非法几何与溢出、嵌套、槽复用、切换拒绝的原子性。
- ARM LM3S811EVB 的 UART1 与 IA-32 COM1 都收到 `P2 BOOT`、`P2 RETURN OK`。两端 probe 还收到 `P2 REG OK`。回执在每次重新链接前记录该镜像的 SHA-256。后一次构建会覆盖同名 ELF。路径和调试信息差异可能改变摘要。
- 未做跨任务机器切换、IRQ 抢占、物理板、Miri、性能或裁剪结论。P7 核对跨任务返回，P8 再覆盖事件嵌套和抢占。P3 先用独立下游项目验证能力约束和静态绑定。

## P3　能力接口与原生组装骨架

**结果**　从 [P2 · 20455b9a](https://github.com/le-monde-bleu/tinkertoy-rs/commit/20455b9a746be5b2b8a37062e03f66a896268a4a) 引入独立的 [tt-composition](../../composition/src/lib.rs)。它只依赖 `tt-modules`。系统包选择功能、组装和底座，`tt-startup` 仍然零依赖。编译目标是稳定 Rust 1.82，组装和构建只用 Rust、Cargo 及 P2 链接配置。

### 谁声明、谁绑定、谁执行

|位置|职责及变化范围|
|---|---|
|[modules/src/services/mod.rs](../../modules/src/services/mod.rs)|沿用 N30 `src/interfaces/ports.rs` 的窄端口方式。`Call<ID>` 表示应用需要的服务，`Service::handle` 表示提供者的单次标量操作。保留 P1 的同步缓冲接口，避免把设备对象传给应用|
|[固定客户端](../../experiments/p3/downstream/src/client.rs)|只接收 `impl Call<32>`，发出 `0x1234`，不知道由谁实现。它是模板内的一个源码模块，尚无独立 crate 隔离|
|[下游配方](../../experiments/p3/downstream/src/lib.rs)|仿照 N30 `systems/common/assembly.rs` 和 `components/composition` 的静态绑定，将具体提供者写在 `Recipe::TABLE`。替换只修改这一项及新增的提供者实现。框架、应用客户端、底座均不变|
|[下游启动](../../experiments/p3/downstream/src/main.rs)|唯一的 `install!` 注入 `Driver`。同一个 `Field` 类型用于构造请求端和接收端。P2 的 `Policy/Trap/Action`、保存和恢复代码不改。独立工程用自己的 Cargo.toml 和锁文件|
|[工作区 smoke](../../systems/smoke/src/main.rs)|将 P2 的 16 号旋转操作移到 `Rotate`，用静态表替代直接匹配服务号。保留一次未经应用端口的 17 号原始请求，用于验证运行时拒绝|

### 重要设计点与取舍

1. **一份表承担两种检查。** 沿用 N30 `components/dispatch/src/lib.rs` 的 0–15 保留区及编号唯一性规则。`Binding::new::<S>` 要求提供者实现 `Service`。`Recipe::TABLE` 在常量求值时验证保留号与重复项。调用端在 `Call<ID>::call` 的内联 const 中检查同表是否包含 ID。消除额外的手写服务需求列表。只对实际实例化的路径成立，未使用的声明可能不触发求值，因此用完整构建核验负例。
2. **用类型携带配方，用借用传入调用路径。** `Client<R,F>` 以 `PhantomData<R>` 标识配方，不复制表或持有全局注册表。主机测试注入本地调用闭包，机器入口注入借用 `Device` 的闭包。应用只看见窄端口。此处只证明该配方有对应编号，任意调用方自行实现 `Call`、选择错误传输闭包或直接调用机器接口的风险仍需单独治理。
3. **静态绑定和动态请求分开。** 表使用只读切片和函数指针，构建期成对检查只在常量求值时运行。真实异常号来自运行时，查表为线性搜索，可能有间接调用。无堆、无字符串查找，暂不引入过程宏、通用图求解器或额外启动封装。不能由此声称零代码开销。P7 再比较静态表与直接分派。
4. **区分未命中与合法返回值。** `dispatch` 返回 `Option<u32>`，主机测试区分 `None` 和 `Some(u32::MAX)`。P2 的机器出口继续将未知请求映射到 `u32::MAX`，线上两者仍不可区分。P7 需明确服务错误约定。当前骨架仅承载无状态单参数服务，不承诺完整 Dispatcher、任务生命周期或权限隔离。

### 验证记录

- [仓库外验证](../../experiments/p3/check.py) 在仓库外复制模板，只重定位清单路径并携带目标配置。用空 target、冻结锁文件及禁用增量的构建测试。客户端文件在替换前后校验同一摘要。单独的测试断言按提供者的既定语义变化，未修改客户端。内置 `Loopback` 返回 4660，下游 `Calibration` 返回 4667，证明调用到不同实现。
- [外部回执](../../experiments/p3/external.json) 记录四个单因素编译拒绝。缺 `Service` 为 E0277。重复 32、占用 7、需求 32 却只绑定 33 分别命中三个不同的 E0080 诊断。验证器同时比对退出状态、错误码与具体线索。错误依赖路径、缺工具链不会误计为通过。
- 外部下游本地提供者版分别链接为 ARM 与 IA-32 ELF，核对 ELF 标识和目标架构。记录的文件字节数包含 ELF 布局，不能当 Flash。外部镜像按计划只做交叉构建。工作区 smoke 的实际陷阱处理路径发生改变，因此复用 [P2 驱动](../../experiments/p2/check.mjs) 更新依赖图后检查两端普通版和寄存器探针，共四次启动、七个主机测试通过。[P3 smoke 回执](../../experiments/p3/smoke.json) 与 P2 记录分开。
- Windows 默认临时路径下 Cargo 深层指纹目录清理两次报 WinError 145。改用主目录下的短临时路径，限定清理本次创建的临时目录，对短暂占用有限重试，完整流程通过。无底座源码、异步借用或回收路径改动，未做 Miri、业务矩阵和资源对比。

### 如何使用和复核

[独立工程模板](../../experiments/p3/downstream/Cargo.toml) 可直接以 Cargo 构建。移到仓库外时把清单的三个 path 和 build 路径改为实际框架路径，并把根 `.cargo/config.toml` 放到下游工程的 `.cargo/`。在下游目录运行 Cargo。下例从框架根目录运行，最后两条只是实验驱动。

```powershell
cargo build --frozen --release --manifest-path experiments/p3/downstream/Cargo.toml --target thumbv7m-none-eabi --features boot --bin field
python -B experiments/p3/check.py
node experiments/p2/check.mjs ../tinkertoy-rs-open/target
```

下一阶段 P4 聚焦任务记录与控制器，沿用 P3 的固定客户端方法，单独证明替换完整任务记录和替换属性组件的区别。

## P4　任务控制块、属性与生命周期

基于 P3 `92e85f9f`。本轮改动只进入 `tt-modules`，无新增依赖、堆分配或 unsafe。机器底座和启动配方保持不变。

### 从 N30 迁入的部分与替换边界

- [任务记录](../../modules/src/task/mod.rs)沿用 N30 的 `src/tasks/task.rs` 与 `src/tasks/attributes.rs`。保留 `Task<S, Properties, IO>`、按值初始化链和终结顺序。Shared 保存处理器编号，Dedicated 和 Recyclable 保存槽号，后者可携带分配凭证。三者均不包含可写机器帧。
- [控制器](../../modules/src/task/controller.rs)把 N30 固定的 `Dynamic<T>` 换成由调用方构造的完整 T。控制器持有 `[Option<T>; N]`，查询只返回共享引用。创建只要求 Status，调整级别才要求 MutableLevel，显式终结才要求 Retirable。无须为最小静态任务伪造状态或回收能力。
- [独立下游](../../experiments/p4/records.rs)固定控制器和 exercise，先填两个槽，再清空并复用首槽。只将 Attributes 换为 Packed 是 Component 替换。Local 自行存放身份、级别与状态，不嵌套 Task，验证的是任务记录整体替换。Local 不含分配凭证，不能用其大小宣称同功能节省。
- `Level` 只存优先级，Attributes 可用单元类型省略 ID 和时间片。Packed 按 4/2/2 位放置 ID、级别和状态。先验证原始 usize 再窄化，避免大 ID 截断后冒充小 ID。16 是该编码的身份容量，控制器容量由 N 决定。
- `Reply` 借用 P3 的 `Call<ID>` 端口，只存一个未读结果，所有 u32 值均可返回。拒绝第二次请求发生在调用端口之前。真实系统调用寄存器和分派留给 P7。

### 时序与取舍

先找空位，按值运行 `Chain(SetLevel, SetState)`，检查 Ready 和接纳回调，最后写槽。后一步失败时，先取得的资源由守卫析构归还。测试中非法级别跳过后续步骤，未就绪和拒收也各归还一次，满表不调用构造函数。正常路径记录到 12345，依次为接纳、撤回、I/O、属性、栈标识。三次失败加一次显式终结共释放四次，重复终结不再释放。

允许 Ready → Running、Running → Ready 或 Blocked、Blocked → Ready。进入 Running 时线性扫描，避免另存一份当前任务索引，代价为 O(N)。仅在单控制器且记录遵守属性语义时成立。撤回失败保留记录，成功先取走记录再调用终结器。回调负责外部副作用，旧槽号仍可能命中新实例。后续 P5 复核队列接纳，P14 复核最后现场访问。

### 实测与复核

[回执](../../experiments/p4/results.json)来自 rustc 1.82.0 的 thumbv7m-none-eabi 与 i686-unknown-linux-gnu 目标对象。两端一致，单位 B，对齐均为 4。前三行用静态数组，无 Status，不进入控制器。

|记录|单条|静态四条|四槽控制器|
|---|---:|---:|---:|
|Dedicated|4|16|—|
|加 Level|8|32|—|
|再加 Reply|16|64|—|
|Recyclable u16 配 Attributes|16|64|64|
|同上改 Packed|12|48|64|
|Local|8|32|32|

Packed 用满 256 个字节编码，Option 不能借用该字段的空闲编码。实测两种可回收记录的 Option 都是 16 B，整表收益为 0 B。没有为此引入额外位图或手工管理未初始化存储。本轮记录额外预留的真实栈空间为 0 B，运行所需栈容量尚未测量。目标布局不等于最终镜像节省。

工作区 11 项通过，其中[任务测试](../../modules/tests/task.rs)四项也通过 Miri。独立下游主机执行三种记录，缺少优先级、永久记录要求可回收、共享栈搭配 Reply 分别因预期约束触发 E0277。测量脚本仅用于复核，临时目录独立编译并从 ELF 读取布局。未改机器路径，本轮不重复 QEMU 启动。

```powershell
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules --test task
python -B experiments/p4/check.py
```

## P5　调度器、事件与就绪队列

基于 P4 `5785ed69`。复用 N30 `b8a2b0b8` 的 `src/scheduling/scheduler.rs`、`scheduler/assembly.rs` 与 `components/scan`。保留固定容量路径，未迁入堆队列、批量事件、延迟策略工厂和历史入口。生产代码仍为 no_std、Safe Rust，无新增依赖。未改底座、启动配方和机器帧。

### 哪些部分可以分别替换

1. **完整调度器**　[下游客户端](../../experiments/p5/client.rs)只要求 Schedule 与 Handle<Create>。先创建槽 0 级别 0，再创建槽 1 级别 3。[Multi](../../modules/src/scheduler/mod.rs) 搭配 Higher 和[独立 Scan](../../experiments/p5/scan.rs) 都选 1，槽 0 就绪。Scan 直接查两个槽的状态和级别，无队列与预算，仅验证共同能力。
2. **事件处理器**　保持 Multi，创建事件改接 Keep 后选 0，槽 1 就绪。[Assembler](../../modules/src/scheduler/assembly.rs)用关联类型选处理器，PhantomData 携带配方类型，省去运行时注册表。高级别可抢占和协作式保留当前任务都是逻辑决策。明确的事件策略可以覆盖默认抢占选择。
3. **就绪存储**　Linked 每个级别只保留首尾，每个任务仅占一条后继链接，存储随 N + L 增长。调度器实际占用的 ID 不超过 N，轮转先取出当前任务再入队，合法调用无需另设队满分支。链式删除最坏扫描同级队列，取最高级扫描级别。Flat 用定长有序数组复核相同轨迹，主机参考模型单独使用 VecDeque。
4. **规则与构建块**　协作模式先保持槽 0，终结后默认顺序为 3、1、4、2。仅在级别 1 按 ID 排序，两种存储都得到 3、1、2、4。Feedback 让级别 3 只运行一拍，耗尽降到 2 并排到原有任务之后，重装三拍。显式优先级变更与自动降级分别检验。
5. **任务能力**　create_ranked 从 P4 记录借用 Priority，固定级别 FIFO 仍可直接传常量。控制器满时构造前返回，越级创建失败不占槽，撤回先 Kill 再终结。两个模块复用同一个 State 枚举，各自持有状态。本轮只验证合作式接纳和撤回，未实现任意事件下的跨表原子同步。

### 验证与测量

[主机脚本](../../modules/tests/scheduler.rs)按 N30 `tools/acceptance/run.py` 的事件顺序，分别以 2、4 个任务跑 28、56 步，逐步核对候选和其余就绪成员。复用历史输入，本轮没有重跑 C++。多级对照覆盖创建、唤醒、阻塞、终止、让出、强制结束、修改优先级、修改自身优先级、时钟、时间片耗尽，以及越界、重复创建和非法状态。工作区 14 项、调度器定向 Miri 3 项通过。

[仓库外验证](../../experiments/p5/check.py)在临时目录运行客户端，两个仅绑定 Create 的配方和 Scan 均不能发送 Tick，缺少 Priority 的任务不能按级创建。前四项为 E0277。两槽调度器装入单槽 Fifo 时，Fits 不成立使 assemble 不可调用，实际为 E0599，已按具体原因校正检查器。补上 Tick 后验证扣减。P4 和 P5 共享[目标对象读取函数](../../experiments/target_table.py)，重跑 P4 与原回执一致。

[目标布局](../../experiments/p5/results.json)在 ARM thumbv7m 和 IA-32 i686 上相同。独立 Scan 为 4 B，两槽四级 Multi 为 104 B，加 OnHigher 路由仍为 104 B。两者能力不同，不能直接当作等功能节省。固定四槽单级 FIFO 和空优先级存储，仅把预算从 u16 换成单元类型，72 B 降至 60 B，差额包含对齐。以上均为对象大小。P8 核验机器抢占，P9–P10 检查最终镜像未选路径，本轮未重复启动实验。

```powershell
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules --test scheduler
cargo clippy --frozen -p tt-modules --tests
python -B experiments/p5/check.py
```

## P6　内存分配器与存储构建块

基于 P5 `f49fa193`，复用 N30 `b8a2b0b8` 的 `src/storage/memory.rs` 与 `src/storage/heap.rs`。生产实现不引入全局堆、unsafe、物理地址授予或新的底座依赖。测试中的 Vec 仅用于主机保存活动块。

### 结构与设计取舍

- **整体替换**　[Allocate](../../modules/src/memory/mod.rs) 用关联类型 `Block<'a>` 允许不同实现携带自己的块表示。[reserve](../../modules/src/task/mod.rs) 只把申请结果装入 Recyclable，控制器沿用 P4 的构造和终结回调。下游 [Pair](../../modules/tests/allocator.rs) 用两个 Cell 和独立 Ticket 表示两个 32 B 逻辑区间，未引用内置账本和块。五个配置共用三槽控制器、两个可分配区间。多留一个任务槽才能区分控制器满和分配器耗尽。
- **局部替换**　固定 Exact，只换 Fixed、Fast、FreeList、Buddy 四种 Book。Fixed 逐位查找，Fast 先找非零字再计算尾零。FreeList 记录有序已占区间，删除后空隙自然合并，元数据槽数也是容量限制。Buddy 用每节点一个占用位表示子树，按最小合适区间拆分，释放时逐级重算父位。
- **对齐**　固定 FreeList，17 B 请求用 Exact、Constant<8>、PowerOfTwo 分别占 17、24、32 B。Aligner 只上调大小，不能单独保证任意起始物理地址对齐。常量对齐要求合适的基址与步长，Buddy 另外保证对应阶的偏移对齐。
- **签发与归还**　N30 的 Block 只记起点和长度。两个同型池可同时分配偏移 0、长度 32 的区间，单凭这两个数无法辨别归属。P6 分离账本数据 Extent 与私有构造的 Block。后者借用签发账本，禁止签发方提前失效，同型不同池在 free 时比较引用身份。显式归还失败返回原块，成功才把所有者置空，随后析构不会重复释放。Option<&...> 借用空指针表示已归还，无须额外布尔字段。
- **回滚与成本**　RefCell 只在操作账本时短暂可变借用，允许多个块同时存活。未接纳的任务沿用 P4 的 Drop 回滚。要求串行且不可重入，第三方账本必须正确维护互斥、拒绝时不改状态、析构时接受合法归还，否则可能断言失败。类型系统不证明这些语义。禁止用逻辑块代替物理栈恢复权。
- **真实字节视图**　另保留 N30 [切片内空闲链表](../../modules/src/memory/heap.rs)，用 16 B 头和相对偏移连接空闲块。数据视图同时受堆与 Region 借用约束。此路径需显式归还，不用于控制器自动回滚。偏移分配器不提供把任意切片解释为所属内存的接口。

### 验证和复核

工作区主机测试 21 项通过，定向 Miri 通过 7 项（控制器替换 1 项、内存路径 6 项）。格式和 tt-modules Clippy 检查通过。

[独立区间模型](../../modules/tests/memory.rs)用 256 项逐字节占用图，每种账本执行 160 步确定性申请或归还，检查可用性、对齐、互斥、边界和最终耗尽。Buddy 只要求存在合法对齐区间，不强制与首次适配选择相同的地址。另对 FreeList、Buddy 和可接受小请求的定长池依次申请 128、128、64 B，均在第三次拒绝。切片堆单独按 256 B 含头部的口径验证，释放中间块后两侧合并，可再申请 240 B。

同一控制器验证接纳失败回滚、耗尽、撤回拒绝、复用和整表析构。另测同偏移异域归还、账本暂拒后重试、33 槽位图尾部、零值和溢出。[仓库外检查](../../experiments/p6/check.py)确认伪造 Block、二次归还、提前销毁签发方分别触发 E0451、E0382、E0505。

[两端回执](../../experiments/p6/results.json)来自 rustc 1.82.0 编译同一控制器客户端和读取目标对象。thumbv7m 与 i686 一致，单位 B。

|测量对象|大小|
|---|---:|
|Fixed<32> 或 Fast<32>，一个位图字|8|
|FreeList<2>|24|
|Buddy<1>|12|
|Allocator<Fixed<32>, Exact>|12|
|对应活动 Block|12|

相较裸固定池账本，组合分配器多 4 B 借用状态。相较两个 32 位区间字段，活动块多 4 B 所有者引用。对象尺寸不含被管理空间，不能推断运行时间和最终镜像变化。未改机器路径，按方案不重复 QEMU，P9–P10 验收产物裁剪。

```powershell
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules --test allocator --test memory
cargo clippy --frozen -p tt-modules --tests
python -B experiments/p6/check.py
```

## P7　系统调用、分派器与内核服务例程

基于 P6 `3d58e22d`。复用 N30 的 `src/tasks/task.rs` 中 Mapper、Injector、dispatch_with 的处理顺序，以及 `components/dispatch` 的调用者约束和调度动作思路。参照 `examples/n15/gateway/system.rs` 的 16–18 号标量入口。本轮用最小通知协议验证接口，未复刻 Gateway 串口读满 32 B 的业务。编号在各自配方内定义。

### 从调用端到返回现场

1. **调用端**　[类型化等待与通知](../../modules/src/services/notification.rs)只要求相应编号的 Call。WAIT 为 17，NOTIFY 为 16，参数是一个 u8 标签。成功值分别为 0x7100 或 0x8200 与标签的按位或。u32::MAX 是本配方拒绝码，P3 的通用标量服务仍可返回这个数。启动系统分别经 Device::call 和 invoke 进入同一机器 ABI。
2. **组装与映射**　[复用 P3 的静态表](../../modules/src/dispatcher.rs)，将表项的函数类型参数化，保留默认标量签名。需要调度的系统改用 Routine<C>，表只存函数，状态由系统持有。常量表统一检查保留号和重复号，客户端实例化时检查缺项。直接匹配的实现须自行维护映射一致性。
3. **分派**　[dispatch_with](../../modules/src/dispatcher.rs)接收已解码的 Request。调用者来自 Context.current，不从参数猜测。一次映射选中一个例程或就地拒绝，前后动作各执行一次。钩子只观察值副本，不能借此改写恢复地址。无钩子时传单元类型。没有引入第二份就绪位图。
4. **例程**　等待要求 Handle<Block>，唤醒要求 Handle<Wake>。P5 Multi 持有唯一调度状态，Pair 另存一个待确认标签。只允许 0 号等待、1 号通知。阻塞前先确认对端就绪，调度成功后才更新标签。错误标签不消耗等待项。等待例程立即返回调度决定，原任务在被唤醒后才读到应答。该方案适用于可在挂起前确定结果的通知，不能直接传回未来才到达的数据。
5. **机器动作**　[双任务系统](../../systems/smoke/src/p7.rs)把决定转换为 Action::Run，核对入口和出口的当前槽。底座在选择目标后仍向原调用者的 sp 写回，再恢复所选槽。返回值与恢复目标分开传递，构件不持有可写帧。底座没有代码改动，未新增 unsafe 或堆分配。

### ABI 与信任边界

|项目|ARM Cortex-M3|IA-32|
|---|---|---|
|陷阱和编号|SVC，r0|int 255，EAX|
|业务参数|r1 指向游标，检查 4 B 游标及至少 8 B 参数窗口|EDX 指向三个 32 位字，检查 12 B 窗口|
|返回和探针|原帧 r0，抽查 r4|原帧 EAX，抽查 EDI|

通用业务只传首个 u32。0–15 保留，4 由底座处理诊断输出。Device::call 拒绝保留号，invoke 把违规视为致命错误。业务拒绝与坏帧处理不同，ARM 游标窗口失败预置拒绝值并跳过上层，IA-32 参数窗口失败走底座致命路径。沿用 P2 的边界测试，没有向实机注入损坏帧。直接获得原始入口的代码仍能发起业务调用，因此服务端也核对调用者，尚未建立通用设备授权机制。

### 验证与结果

- [主机对照](../../modules/tests/dispatcher.rs)固定调用脚本，分别换完整调用端和 WAIT 编解码。固定例程和调度器，换直接分派和表分派，再单换映射函数。十个请求逐项核对调用者、结果、下一槽、对端状态和钩子顺序。固定通用分派函数及编号，换整组例程后再单换接收例程，两轮有效等待、完成各两次，拒绝路径不多计。
- [外部工程](../../experiments/p7/external.json)复用 P3 临时工程，原标量提供者及两端构建通过。新增缺服务、保留号、重复号三项 E0080，以及缺 Wake 的 E0277。静态检查不能证明任意函数的行为符合其编号。
- [两端回执](../../experiments/p7/results.json)记录 ARM QEMU 和 IA-32 v86 的 UART 和 ELF 哈希。两个目标均完成 0 → 1 → 0 → 1 → 0。先拒绝越权、超宽参数、未知号 255 和不匹配通知，再观察主任务 ACK3、工作任务 ACK3、主任务 ACK9。两种 ACK3 的原始值不同，可发现写错帧。最后一次工作任务的返回未恢复，未计入已观察应答。
- [仅计时配方](../../systems/smoke/src/clock.rs)只绑定 18 号读时钟，关闭 RX。两端都拒绝 16 和 17，并观察到真实定时中断推进计数。对照镜像含两个输出标记及 Pair、Multi、worker 符号片段，计时镜像均缺失。此为路径裁剪抽查，共用串口诊断仍在。最终二进制全面裁剪留待 P9–P10。
- 工作区 24 项通过。定向 Miri 3 项仅覆盖主机替换路径。Clippy 的宿主检查仍有底座既有的 Parents 未使用和 System 类型复杂度提示。P8 再验证异步抢占和事件嵌套。

### 复核命令

```powershell
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-composition --test dispatch
python -B experiments/p7/external.py
node experiments/p7/check.mjs ../tinkertoy-rs-open/target
```

机器实验抽取 P2 的依赖哈希校验、启动和 UART 比对为 [machine.mjs](../../experiments/machine.mjs)，直接用 Cargo 构建当前配方，不复用旧镜像。Python 和 Node 仅用于验证。

## P8　线程、事件与静态多任务

基于 P7 `667c2ac5`。对照 N30 `b8a2b0b8` 的 `components/dispatch/src/lib.rs`、`src/system/runtime.rs`、`src/scheduling/events.rs` 及 `examples/n17/station`。沿用 N17–N21 的任务清单、容量泛型和显式机器动作，复用 P5 的 Multi 和 P2 的现场管理。未修改底座、未引入堆分配或新的 unsafe。

### 同一段业务如何换执行模型

两个系统调用同一个 [sample](../../systems/smoke/src/lib.rs)，把 12 位满量程输入 4095 换算为 3300 mV。输入经过 black_box，两端均先断言结果再打印。这里验证非阻塞业务可复用，未接真实传感器。

|选择|[线程系统](../../systems/smoke/src/threads.rs)|[事件系统](../../systems/smoke/src/events.rs)|
|---|---|---|
|入口|清单中的函数接收线程端口|注册表中的无参机器事件入口|
|执行状态|9 个独立栈，2 个优先级，Multi 管理状态|1 个共享栈，最多 2 层活动事件和 1 个等待项|
|调度与返回|时钟、阻塞、唤醒、退出，Run 或 Retire|投递、替换、完成，Enter 或 Return|
|阻塞|线程端口实现 Suspend|不提供 Suspend，原始阻塞号也被拒绝|

模型切换同时改变入口、栈配置、允许的服务和返回规则，计为配套替换。注册表和处理器可在事件模型内部独立替换。

### 设计与问题处理

- **任务清单只写一次。** [Thread、stacks 和 start](../../modules/src/execution.rs)从一个数组取得入口、栈大小、优先级和初始就绪标志。任务数由数组类型约束，机器槽、调度器容量及栈表共用 N。0 号从 main 启动，其余任务通过公共 worker 读取真实槽号后选择入口，不需要每个任务各写一份汇编。未就绪项仅延后加入调度器，物理栈仍预留。
- **防止启动时两边各选一个任务。** 若创建高优先级任务时立即抢占，调度器可能已切换，底座却固定从 0 启动。start 消耗初始调度器，发现非空、非法级别或最后选择非零槽即拒绝。主机以第 12 槽做对照，启动时暂缓发布通过，之后 Create 成功抢占；启动即抢占被拒绝。
- **用真实时钟区分抢占和主动移交。** 主任务只开一次抢占窗口。唯一触发首次选中槽 1 的分支是硬件 Tick，状态查询不切换，期间没有 Yield。后续时钟不再轮转，避免将模拟器时序差异混入阻塞和退出验证。该策略只用于可重复验收。
- **共享栈只有一份父帧记录。** N30 的上层 Events 还记录父栈指针。P2 已提供 Parents，故上层只保留活动编号、待处理编号和两个计数。完整入口使用函数指针类型，不将整数转换为可执行地址。完成时选择可运行的同层后继，否则恢复父调用。
- **深度与排队容量分别检查。** N30 在判断是否嵌套前先查深度，导致深度已满时本可排队的事件也遭拒绝。本轮只在需要新帧时查 D，排队单独查 W。更高编号先行，同级稳定，协作配置使用 FIFO。队列只保存编号，实际开始时才查入口，运行中的旧处理器继续执行，已排队的下一次调用采用新处理器。活动和等待项都禁止注销。

### 轨迹与证据

[机器回执](../../experiments/p8/results.json)包含 ARM QEMU 和 IA-32 v86 的四份串口轨迹及 ELF SHA-256。两个平台各运行一个线程系统和一个事件系统，九任务容量测试合并在线程系统内。

- **线程**　0 被时钟抢占 → 1 执行采样并阻塞 → 0 恢复并唤醒 1 → 1 校验局部数组后退出 → 0 从唤醒调用返回并阻塞 → 2 至 7 依次核对进度并退出 → 8 唤醒 0。最后 0 核对计数和局部数组。槽 8 在观察终点仍就绪。所有槽均实际进入，非仅编译通过。入口还用当前现场、偏移和栈长前缀交叉核对窗口基址，数值只用于诊断。
- **事件**　空闲时完成被拒绝。事件 1 进入后投递 2，2 在满深度下排队 1、替换其入口并尝试非法阻塞。2 返回后旧 1 校验局部数组，再完成并进入新 1，最后回到主调用。对照时额外保留 P2 的 r4 或 EDI 探针。检查覆盖选定现场和局部数据，不能据此推出任意栈溢出隔离。
- **主机**　工作区 27 项通过。定向 Miri 通过 [3 项](../../modules/tests/execution.rs)，含独立稀疏注册表替换、队满、超深、忙时注销、协作 FIFO 与延后接纳。Miri 不运行切换汇编。tt-modules Clippy 和工作区格式检查通过。
- **编译期**　[审计回执](../../experiments/p8/audit.json)确认共享栈模型缺 Suspend、错误入口签名、启动任务未就绪和初始优先级越界分别按预期拒编。硬件时钟中断已覆盖，未加入 UART RX 和连续高频抢占压力实验。

### ARM 链接预算

从 ELF 的 .stacks 地址与大小核对 8 KiB SRAM，单位 B。每槽含 16 B 间隔，链接脚本另保留 2048 B MSP。

|配方|栈区前数据及对齐|任务栈区|MSP 前剩余|MSP 预留|
|---|---:|---:|---:|---:|
|事件|48|2064|4032|2048|
|九线程|240|5136|768|2048|

九线程的栈长为 768、640 和七个 512 B。以上是静态预留，未测动态栈水位。两个配方任务数、处理器及诊断状态不同，不能将差额归因于执行模型本身。P9–P10 再检查最终镜像裁剪。

### 复核命令

```powershell
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-modules --test execution
node experiments/p8/check.mjs ../tinkertoy-rs-open/target
python -B experiments/p8/audit.py
```

审计脚本先比较本地四份 ELF 与归档哈希，再读取 ARM 栈区。编译环境变化时先核对新旧轨迹、工具链与哈希差异，避免混用结果。

## P9　原版三个应用与同功能核对

基于 P8 `29909b4b`。完整的任务拓扑、服务编号、输入、预期状态、异常记录及修正依据见 [P9 复核说明](../../experiments/p9/README.md)。本轮完成两端功能核对，未提前冻结 P10 的基线 A。

### 迁移与取舍

- **保留业务入口，移动依赖边界。** N30 的 [Monitor](../../apps/monitor/src/lib.rs)、[Actuator](../../apps/actuator/src/lib.rs)、[Gateway](../../apps/gateway/src/lib.rs) 仅改变导入来源。抽取 N30 的 `src/system/app.rs` 和 `src/services/wire.rs` 中灌溉专用的端口、消息、阈值、阀门状态和有界协议转换，放入 当时的 [apps/protocol](https://github.com/le-monde-bleu/tinkertoy-rs/blob/eebf551c9f4f742e8132283ae5c9a2623d1b7445/apps/protocol/src/lib.rs)。保留固定缓冲格式化，省去可选通用格式化路径。框架不引入灌溉业务。三个二进制共用一个 Cargo 包，包依赖图可见三个应用，单个配方只调用选定的应用。不能用 Cargo 依赖图单独证明最终裁剪。
- **事件模型复用 P8。** N30 `systems/common/events.rs` 的业务操作通过 [事件端口](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/event_port.rs)适配。Monitor 固定采样槽号，更换其处理器改变阈值方向，通知嵌套期间不再启动同一轮采样。Actuator 协作式完成，优先运行已排队后继。无后继时继续读取同一 IRQ 留下的命令，若产生新事件就用 Return(Some) 复用离开帧，避免为空闲入口反复压栈。
- **接收状态与现场分离。** N30 Workers 同时记录栈位置和接收进度。[Readers](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs)只留逻辑任务号、固定缓冲区与进度，使用 P5 Multi 和 Fifo，底座独占保存栈指针。队首决定唯一写入行，满帧先出等待队列再唤醒。无等待者时不取下一字节。若当前是空闲任务则立即让出，转换线程间采用协作调度。三个转换入口共用同一函数。
- **分派按需要绑定。** 事件系统直接匹配，Gateway 复用 P7 的 Client、常量表和 dispatch_with。16、17 的成功操作可以继续排空接收数据，18 直接返回原始字，零值和全 1 都是合法负载。完成字节视图不会跨中断借出。三个镜像均无全局堆、新增 unsafe 或底座改动。

### 实验结果与边界

工作区 30 项测试和定向 Miri 3 项通过。[主机用例](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/tests/roles.rs)核对边界、队列顺序和协议拒绝。ARM 每个应用运行 P9、N30 和修正 C++，IA-32 每个应用运行 P9 和 N30，共 15 个镜像。五份同应用输出保持一致。[原始串口回执](../../experiments/p9/results.json)保留问候地址，[审计结果](../../experiments/p9/audit.json)记录归一化哈希、ELF 标记和补丁摘要。

早期 Gateway 标准输入超时后，ARM 改用历史回环串口。N30 Monitor 在默认计时下出现单次超时，三种 ARM Monitor 最终统一使用历史虚拟计时参数。单列了这些偏差，不把定时行为、长期无丢帧或作者原样版本记作本轮通过项。当前只覆盖分片、受控轮次和有界连续接收，未实现通用过载保护。

### §7.4 裁剪证据交接

|已有组合|P9 能确认的内容|P10 还需补的最小对照|
|---|---|---|
|09 事件与线程，02 调度|两端 Monitor、Actuator 出现 Events，未见 Multi、worker 和 HTTP 标记；Gateway 相反|从 P8 同业务配方核对栈区及注册表，P5 的 Scan 与 Multi、开关时间片分别验单实现产物|
|06–08 调用、分派、例程|Gateway 选表，事件应用直分派。三者均选 RX，只有 Monitor 开时钟|复用 P7 clock 作无 RX 对照，核对硬件使能和缓冲。固定服务单换直接路由与表，按需补单项关闭及无钩子配方|
|01、03、10 约束、内存、任务记录|三者用静态栈和固定缓冲，适合作无动态账本侧对照|复用 P4、P6 记录与算法生成最小单选产物，检查固定池、Buddy、未选属性及约束代码|
|04、05 现场与切换|两种事件深度与无嵌套线程、两套目标 ABI 已有运行轨迹|复核每目标唯一机器实现、父帧存储及非目标符号。不能只根据标记缺失判断完全消除|

标记检查依赖本轮编译器和符号形态，内联、合并、剥离都可改变结果。后续先复用以上镜像，再为仍无单变量对照的部分补测。

## P9.5　架构中立性与底座精简

起点 `48a3d412`。原版 [Dispatcher](https://github.com/0xTinkertoy/Execution/blob/22df9e9ab55ab9e7d325504b614452e038280908/Sources/Execution/Common/Dispatcher.hpp#L91-L142) 把任务、标识、映射、切换和注入点作为模板参数。Gateway 的 ThreadDispatcher 和 Moisture 的 EventDispatcher 选择不同任务和切换器。这里复用“决策可组合”的思路，保持机器帧和实际切换由可信底座配套掌握。

- **只存运行时需要的值。** [Config、Startup、Policy](../../foundation/common/lib.rs) 分别表达静态几何与 IRQ、启动接线、运行决策。Machine 只存 P::State、父帧和保存槽。Clock 选 Counter，其他配方可沿用 Self。删除 DIRECT、CUSTOM、Inbox、Console、System、pass 和默认不可达的第二分派入口。旧外部配方需迁移，八个现用配方均已更新。单槽系统可省略 worker，多槽系统需要正确提供该入口。
- **在 ABI 边界转换一次。** [Mapper](../../modules/src/dispatcher.rs) 默认仍取 u8，也可选实现 TryFrom<u8> 的键。时钟用 ReadTime，客户声明和实际路由共享 Clock::TABLE。Gateway 保留表，Monitor 和 Actuator 直接匹配。没有增加二次分派循环、堆或运行时注册表。线程自查从硬编码的 7 改到该系统的 25，ARM 删除 2、6、7 的免参数解码分支。
- **用相对位置验证栈。** 移除 Context.sp。九线程由任务声明独立推导各栈相对起点，与底座报告的窗口逐次对照，继续检查帧偏移、抢占恢复和栈哨兵。原先从首帧推算并保存绝对基址的 Option 随之删除。启动问候基址保留以兼容 P9。机器还负责槽和父帧约束，模型选择、优先级和服务语义留在系统层。
- **优化过程。** 第一版运行时累加前序栈尺寸，九线程 ARM / IA-32 镜像较 P9 多 52 / 184 B。仅换布尔断言仍多 36 / 124 B。改用 const 起点表后降到 8688 / 11421 B，再迁移槽查询并清理 ARM 解码后为 8536 / 11409 B。中间值只作调试记录，正式对照见[实验记录](../../experiments/p95/README.md)。不把编译器布局变化归因于某条指令。
- **结论。** 框架 Rust 净减 127 行，配方增加 46 行，两者共减 81 行。分支代理共减 27。31 项宿主、9 项定向 Miri、两端 18 条轨迹通过。保留单核固定槽、共享栈嵌套限单槽、标量服务 ABI 和固定动作集。P10 仍需完成仓库外替换与最终裁剪验收。

## P9.6　静态组装约束审计

基线 [P9.5 · 497a31d0](https://github.com/le-monde-bleu/tinkertoy-rs/commit/497a31d0aebfdb0cbd1c8d1ead7d30b7ff2a2178)。[十类 Module 审计与实验记录](../../experiments/p96/README.md) · [编译反例](../../experiments/p96/probes.json) · [下游接入](../../experiments/p96/external.json)。

### 从五个可编译反例确定修改范围

P9.5 的多槽系统可缺失工作入口，延迟启动也能漏写。多槽与父帧嵌套能同时配置，但真实进入只允许一个机器槽。另一方面，仅构造客户端可能不触发重复号检查，固定零对齐把永远不可用的配置伪装成一次分配失败。固定旧提交重编确认这五例都能通过。P9.6 在相应构造或使用点拒绝它们。测试未运行非法机器镜像，也不推断它们必然产生内存错误。

### 设计与工程取舍

1. **把已知事实用到最后一个使用者。** [安装宏](../../foundation/common/port.rs)从 STACKS 的数组长度取得 N，保留显式指定并核对类型的形式。每个事件实例与底座共享 Driver::DEPTH。[Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs)由读者数推得空闲槽加读者总数，贯穿接收行、调度器、等待队列和机器栈。[通知](../../systems/smoke/src/p7.rs)只填一次槽数，Pair 本身要求二槽，改成三槽时编译器拒绝。没有把每一个内部参数提升为公共接口。
2. **用入口本身表示可用性。** 从默认不可达的 worker 方法改为可选的有类型函数。最初用 Option<fn(Device) -> !> 再由底座桥接到机器 ABI，ELF 中仍有独立转发函数。最终直接复用 Handler，工作入口是安全的 extern "C" fn() -> !，无需额外开关、原始栈指针或运行时查表。首次启动和休眠槽重启由底座写入同一个入口。恢复已保存现场仍执行原窗口与槽检查。主入口仍接收 Device。下游旧 fn worker 需迁移。
3. **把协议号留在一处。** [组装库](../../composition/src/lib.rs)对直接路由提供小型声明宏。枚举判别值排除重复，const 排除保留号，生成的 TryFrom 只接受已知编号。四个直接分派实例穷尽匹配并显式拒绝上下文不合法的请求，时钟也用同一宏定义表的键。移除事件调用端的 16 加偏移约定。保留表驱动服务的 Recipe 和 Client，在构造客户端时强制求值 TABLE，在调用实例化时检查 ID。不能由穷尽匹配推出处理器行为正确。
4. **静态和动态共享构造器。** [固定池](../../modules/src/memory/mod.rs)用整字和尾部低位一次初始化位图，多余字保持零。常量池在求值时拒绝位图不足及容量乘法溢出，动态数量沿用构造检查。Constant<0>::size 从返回 None 改为编译失败，实际零字节申请仍返回 None。静态栈布局也改用 checked_add，避免依赖优化配置的溢出行为。
5. **修复下游漂移。** P3 外部示例还使用旧 Policy<1>。仅迁移[系统入口](../../experiments/p3/downstream/src/main.rs)，复用 P7 的外部构建和八个负例。客户端摘要不变。没有重新执行不受影响的历史完整矩阵。

### 结果与保留边界

33 项主机、17 项定向 Miri、两端 18 条模拟器轨迹通过。框架 2586 → 2614 行，系统 909 → 931 行，合计增加 50 行。控制流文本代理 442 → 460。公开 trait 和 unsafe 词数不变。16 个镜像的可写节均持平。IA-32 九线程增加 16 B，其余持平或缩小。只报告静态节大小，不外推执行时间。新增约束限定在使用这些接口的配方。自定义系统可以绕开标准路由，类型系统也无法验证外部实现的语义、独立硬件写者、栈峰值或业务中断是否配齐。P10 仍需独立验收。

## P10　第一阶段综合验收和基线 A

[验收报告与复核步骤](../../experiments/p10/README.md) · [源码输入](../../experiments/p10/results/inputs.json) · [目标记录](../../experiments/p10/results/report.json) · [十类覆盖](coverage.csv)

### 从干净工程到下游

P9.6 已推送 8a8ac4fe。新检出只取当前 Cargo 包、配置及必要试验材料，空 target 先跑原提交，修复后重新创建空 target。外部独立工作区不依赖根工作区成员继承。复制 P3 的独立清单、锁及目标配置，用路径接入只读的公开包，P5 的扫描调度器直接作为下游模块。生产输入与最终副本按 LF 逐文件相等。历史例程不进 Cargo 图。产品构造不依赖 Python，Node 和 Python 负责实验编排与观测。

新增 [Air](../../experiments/p10/app.rs) 将应用判据放在固定客户端，第一组以作业优先级决定调度，第二组由服务分派到两槽控制器。两组各自保持相同客户端和输入，在各自组内做单因素变化。逻辑作业号与机器恢复槽分开，未把两个作业虚报为两个线程。表路由使用命名常量解决临时数组不能借用到 static 的 E0716，无需泄漏对象或堆。受控副本嵌套时曾触发目标配置重复，保留父级一份配置，继续由 link.rs 拒绝重复板级标志。

### 从异常结果倒查代码

[首次构建](../../experiments/p10/results/initial-report.json) 中 Monitor、Actuator 比 N30 在两端都大。对照 [ELF 与反汇编](../../experiments/p10/results/disassembly.json) 发现小队列也拉入通用搬移和错误格式化。[改动](../../modules/src/execution.rs) 在已判满和处理器查找成功的分支内分别逆序右移、顺序左移。保留满队列拒绝、绑定忙、嵌套返回与失败时原状态，成本仍为有界线性。新增四行有效代码，两个事件应用 ARM 分别下降 884、894 B，IA-32 下降 4280、4392 B。Gateway 与初测二进制一致，是无关路径对照。

Gateway 的机器 STATE 对 N30 多 32 B。ARM 启动时 MSP 峰值 400 B 落在 memcpy，首个任务后内核峰值 160 B，联合 1040 B，较 N30 多 8 B。区分一次性启动、活动峰值与预留。没有为缩小启动峰值引入新的 unsafe 初始化。小型开关也非必然节省空间，单项表与直接分派在两端装载内容逐节相同，Budget 从 u16 换为 () 后 ARM 受对齐抵消，扫描调度器在 IA-32 增加 577 B。保留反例及全部结果。

### 验收判定

宿主与 Miri 各 33 项通过。当前两端 18 条轨迹、N30 六条、修正 C++ 三条及独立下游 20 条通过，C++ 六份原样和修正 ELF 重建匹配。独立替换、ABI 配套替换、功能关闭分开登记。五对差分点各在两端核验，压缩 SP 轨迹可离线重放。共用插件与 P1 哈希不符，改用仓库源重新编译并登记实际哈希。无同配置 IA-32 C++ 数据，无 IA-32 活动栈数据。只冻结已测配置，保留 P11 针对行为和资源协议的反例空间，不外推至任意构件。

## P10.5　Gateway 专项优化

P10 已推送 c8ce7c15。保留 A，后续沿用 [本轮差量](../../experiments/p105/results/delta.json)。[完整实验、未选方案和复现步骤](../../experiments/p105/README.md)。

1. 旧判断将大部分 Flash 差距归于调度器和缓冲协议。逐项实验显示最大单项是 assert_eq! 引入的格式化。保留相等判断和失败终止即可省 1356 B ARM Flash。IA-32 还嵌入 panic 源路径，等长目录消除了 16 B 偏差。
2. 借鉴原版 ThreadScheduler 的 idle 后备。四个机器帧照常建立，只把三个读者接入协作 FIFO。用空结果映射槽 0，去除为 idle 模拟的第二优先级。复用永久工作任务的 Vacant 表达是否已启动，避免复制一份生命周期状态。独立换成 Linked 单级就绪存储仍通过。字累积增加 24 B，直接映射只减 20 B 且重复路由，均放弃。
3. 将帧和 FIFO 空值改在编译期构造。ARM 启动峰值依次 400 → 352 → 344 → 224 → 104 B。boot 的临时复制消失，可信机器底座源码和接口未动。运行内核 160 → 120 B，联合活动 1040 → 984 B。保留四槽和栈预留。服务异常仍有 103 次。
4. ARM Flash 5976 → 3884 B，非栈静态 RAM 272 → 232 B，IA 文件量 8221 → 5884 B。核心和系统接线合计净增 4 行，函数、分支、循环、短路数量不变。两端各十次 Gateway 运行通过，宿主 34 项、Miri 角色 4 项、P9.6 两端构造约束均通过。未重测无关应用。运行内核峰值仍高于修正 C++ 的 84 B，后续不以联合峰值替代单项比较。

## P10.6　构件可组合性

对照 [P10.5 eebf551c](https://github.com/le-monde-bleu/tinkertoy-rs/commit/eebf551c9f4f742e8132283ae5c9a2623d1b7445)。[下游实验、资源表和复现步骤](../../experiments/p106/README.md) · [台账 J1–J5](INVARIANTS.md)。

1. **从原版选择组合点。** [线程例程 261–391 行](https://github.com/0xTinkertoy/Execution/blob/22df9e9ab55ab9e7d325504b614452e038280908/Sources/Execution/SimpleThreadBased/KernelServiceRoutines.hpp#L261-L391) 把参数提取、初始化和接纳拆开。P10.5 已有静态表、逻辑控制器与调度事件。缺口在于每个系统都要手写参数和回复转换、成功发布条件以及属性转发。用两个可独立调用的[任务服务函数](../../modules/src/services/task.rs)复用已有代码。无需再引入通用建造者对象、参数游标或运行时服务容器。
2. **把同一条声明用于调用端和提供端。** [操作类型](../../modules/src/syscall.rs)携带参数、服务号与关联回复。应用可以只接受 `impl Invoke<Admit>`。[组装宏](../../composition/src/lib.rs)为同一列表产生静态表与 `Provides<C, O>`。仅按编号检查会误接同号异型操作。仅按操作类型绑定，则同一配方为多种状态提供路由时会串用能力。两种错误均有拒编用例。业务状态由处理器显式借用。完整字服务保留原接口，避免拿 Gateway 的有效字值充当错误。
3. **去掉重复工作。** 初版在表查找后又核对服务号，适配器接受函数指针。将已选定操作的调用者和参数字交给泛型 FnOnce 适配器，保留动态解码和分派前的保留号检查。探索配对的 ARM / IA-32 增量为 68 / 80 B，定稿降到 28 / 64 B。只保留定稿的完整证据，未将联合变化归因于某一条指令。
4. **组合 TCB 而不复制状态。** [With](../../modules/src/task/with.rs) 在基础记录之外持有附加属性，按已有能力转发。嵌套结构本身给出终结顺序。按字段声明顺序丢弃时也先释放外层属性。创建前的失败由所拥有资源的 Drop 回滚，只有成功撤销才显式终结。返回的槽号与调度选择含义不同，例程分别交给业务和系统。使用真实有限内存池验证故障后的容量恢复。主机用非 Copy 嵌套属性，双端在一个永久机器任务内管理两个逻辑槽。
5. **验证。** 宿主 39 项、定向 Miri 5 项、每个目标 1 正 13 负，均符合预期。两版各 6 个负载 × 2 平台，共 24 次配对运行，另采两条 ARM 栈轨迹。首轮重放器把服务负载归入需 UART 接收中断的一类。确认实际 12 次应用服务和 1 次写服务后，[重放器](../../experiments/tools/active_report.py)按 jobs 要求 SVC，驱动另查 13 次软件保存。旧负载规则不变。构建输入统一 LF，IA-32 根目录与 P10.5 等长，避免源码路径影响归因。
6. **代价和边界。** 核心 2814 → 2951 行，分支 139 → 140，循环和短路不变。下游差异接线 92 → 67 行。任务服务 ARM Flash 3984 → 4012 B，IA-32 文件 5655 → 5719 B。机器状态均 148 B，ARM 运行内核、任务、联合活动分别为 128、128、256 B。五个未选功能的配方共十对分配节摘要相同。底座源码、依赖方向和栈配额未改。P11 仍需研究迟到操作和最后访问顺序，不能从这些测试推出任意第三方履约。

## P10.7　Dispatcher 归库与职责审计

[P10.7 逐项审计与复现](../../experiments/p107/README.md) · [安全不变量 J6–J8](INVARIANTS.md)

1. **按运行职责检查十类 Module。** 配方作者选择映射、例程和通知策略，选定后查表、拦截保留号、校验调用、解码业务参数都属于可复用行为。除 Dispatcher 外，又找到系统调用客户端和已选例程适配器两个相同问题。把三者分别移入 [dispatcher.rs](../../modules/src/dispatcher.rs)、[syscall.rs](../../modules/src/syscall.rs)、[services/typed.rs](../../modules/src/services/typed.rs)。TCB 改为只引用调用能力。调度事件处理器、任务接纳与设备配方各有本地语义，未强行转移。底座没有变更。
2. **接口随使用者，选择随配方。** Recipe 是静态表接口，Provides 描述按状态和操作区分的能力。把它们放在功能库，使 Client 在实例化时即可检查绑定，避免功能库反向引用组装库。表项字段保持私有，查找仅在库内可见。[组装库](../../composition/src/lib.rs)保留两个声明宏和旧路径的名称导出。旧名称和新名称指向同一类型，不引入转发实现。单独移动 dispatch_with 会把表和 Mapper 的实现拆到两个包，仍需回接类型和查询接口，故一并移动。
3. **用物理缺包验证边界。** 原分派对照测试迁至 [modules/tests](../../modules/tests/dispatcher.rs)，直接键宏和混合配方仍在 composition 下验证。仓库外工程只复制 tt-modules、tt-startup 和 P7 入口，双端均完成主任务和工作任务通知。固定名义类型约束，复用原下游脚本验证兼容性。宿主 39 项、定向 Miri 8 项、每端 1 正 13 负、P3/P7 外部提供者及 8 个拒编检查通过。
4. **控制基线漂移。** P10.6 未单独提交，先保存相对 eebf551c 的最小源码差量并校验原始摘要。发现 Windows Git 自动转换换行导致摘要失败，仅在应用差量时禁用该转换，不修改用户 Git 配置。比较相同目录中的两版加载节，IA-32 的行号常量和函数次序可能变化。首轮 6 组和最终含标量服务的 7 组分别留证。判据为行为、资源指标和正负裁剪证据，不要求所有地址相同。
5. **结果。** 核心 2951 → 2964 行，其中组装库 175 → 41 行，系统接线 948 → 949 行。核心函数、trait、分支、循环、短路、unsafe 计数不变。7 组 × 2 平台的代码或加载量、加载内存、.bss、机器状态和栈预留均不变。ARM 类型化服务运行内核、任务、同时联合峰值仍为 128、128、256 B。两平台各用 5 种配置核对 6 条路径的选择性。未测 IA-32 运行栈，未扩展硬件权限或引入新的跨构件协议。

## P10.8　服务目录和应用职责

1. 将服务入口移入 [services/mod.rs](../../modules/src/services/mod.rs)，Rust 模块名与引用不变。P10.7 历史对照脚本在隔离工程恢复旧文件名和固定版本的应用源码，避免将前后版本混编。
2. `Watch` 出现在 SensorPort 和 Monitor 的签名里，保留在协议库。原 `Watch::sample` 的调用者只判断是否触发，改为 [Monitor](../../apps/monitor/src/lib.rs) 私有布尔判断。消息编码仍由端口完成。[Actuator](../../apps/actuator/src/lib.rs) 拥有 Gate 的状态转换规则，系统 Driver 持有唯一实例。原协议库的 translate 与 Output 移到 [Gateway](../../apps/gateway/src/lib.rs)，外部统一通过 Gateway::handle 调用。旧业务符号不再从协议库导出。
3. 阈值、阀门重复设置、输出过短的断言移到各应用，系统保留分片和端到端转换测试。[宿主 42 项](../../experiments/p108/host.txt)通过。执行 `cargo test --frozen --workspace --lib --tests`，使用 `P9_ONLY=arm,pc,p9,gateway,monitor,actuator` 运行 `node experiments/p9/check.mjs ../tinkertoy-rs-open/target`，输出保存到 [uart.json](../../experiments/p108/uart.json)。再执行 `python -B experiments/p108/check.py`。两平台六组业务字节和分片与 P10.7 一致。IA-32 Monitor、Actuator 的启动栈地址改变，已分别与新 ELF 核对。底座未改，本轮未复测完整历史矩阵。

## P10.9　应用独立性、Constraints 与 N30 复用取舍

P10.8 分开了业务逻辑，但一个独立运行的湿度算法仍要导入包含阀门和网关接口的协议库。以“只拷贝一个应用还能否使用”为验收条件，工作区由 9 包减到 8 包。

- [Monitor](../../apps/monitor/src/lib.rs) 持有 Watch 和 SensorPort，[Actuator](../../apps/actuator/src/lib.rs) 定义 ValvePort 和 Gate。端口由需要能力的一方定义，系统用本地类型实现，应用不知道串口、调度器和启动方式。去掉三个只有一个实现的应用 trait 及 App 包装。换业务入口时直接改系统配方。
- [灌溉帧](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/protocol.rs)仅由系统收发两端共享。[Gateway](../../apps/gateway/src/lib.rs) 自有的 32 B 请求格式与 8 B 灌溉帧分开。新增独立应用不必扩展这两种格式。`tt-irrigation` 仍是包含三份配方的系统包，构建该包可见三个应用依赖。
- [同步服务](../../modules/src/services/mod.rs)的 `Process<IN, OUT>` 原来只有演示系统使用。改为 `invoke(input, output, run)`，通过 FnOnce 接收函数或闭包，输出长度从切片获取。演示系统和网关共用一次受检切片，成功直接交回借用前缀。旧调用者需改签名。没有新增分发表、注册流程或堆分配。
- 保留分散的 Constraints。任务的 Compatible、调度事件的 Handle、调用的 Provides 约束不同使用点，服务号冲突由常量表检查。集中声明会重复描述相同关系。端口的业务行为和设备事件顺序仍需测试。
- [审查和复现](../../experiments/p109/README.md)记录取舍。42 项主机测试、3 个仓库外应用、24+6 个约束用例、双平台启动与探针、6 组串口回放通过。按 P10.8 规则独立核验栈地址。核对 P10.7 重放输入的仓库源码哈希，没有重跑历史性能实验。本轮不涉及新的机器操作与异步所有权，未重复跑 Miri 或全量性能矩阵。

## P10.10　任务服务与调用客户端的依赖边界

- **先冻结再修改。** P10.9 是工作区快照，HEAD 仍为 P10.5。以 [24 文件摘要和同配方基线](../../experiments/p1010/before.json)及[反向补丁](../../experiments/p1010/before.patch)固定输入。也复核了 P10.7 旧重放路径的仓库源码摘要。
- **只抽取两项行为。** [任务服务](../../modules/src/services/task.rs)不再知道 Controller 或容量 N。接纳和撤回都通过闭包把调度决策带回控制器，避免服务直接修改槽。保留原 Controller 的固有方法，由 trait 实现转发，代价是两段短签名。独立单槽实现验证接纳失败不发布、撤回失败保留、成功只终结一次。
- **改变源码依赖方向。** [客户端](../../modules/src/syscall.rs)可单独编译。Dispatcher 依赖调用侧定义的 Catalog，使用 const 循环从原表生成 256 个布尔值，客户端只在常量上下文索引，不持有副本。H 区分签名，内置 H 仍含上下文类型。`typed_routes!` 同步生成 Provides，无第二份手填清单。手写 `Provides<C,O>` 需改成 `Provides<Routine<C>,O>`，显式指定任务服务泛型参数的调用者需去掉 N。
- **代价。** [同口径结果](../../experiments/p1010/README.md)为 2962 → 3016 有效行，trait 34 → 36，函数计数 278 → 282。分支 140 不变，循环增加 1，短路增加 2，均在编译期检查路径。六个镜像的加载量、BSS、机器状态及栈预留均无增长。未测运行时延与活动栈，不据此宣称所有实现零成本。
- **边界。** 未改动底座，未拆 crate。保留已有状态枚举、事件类型、协议类型和硬件配套关系。44 项主机测试、两平台约束回归、独立替换和裁剪检查见实验记录。类型系统不验证外部控制器的事务语义或自定义目录的诚实性。

## P10.11　把启动宏展开的 unsafe 收回底座

**动机。** P10.10 的上层已经使用 `forbid(unsafe_code)`，但外部宏展开仍引入两个 unsafe 函数、两个 unsafe 块及导出属性。按展开后的 crate 归类会把系统二进制和依赖一同计入 TCB。工作区尚未单独提交 P10.10，本次用[反向补丁](../../experiments/p1011/before.patch)恢复其底座，并核对 P10.10 的 24 个核心输入摘要。

**设计。** [安装宏](../../foundation/common/port.rs)保留旧调用形式，`#[used]` 保证编译器生成所选绑定。安全函数 bind 仅发出汇编指令段声明，`sym` 连接具体化的私有初始化和异常处理函数，`const` 提供布局。汇编传入状态与栈的基址，上层没有原始地址或导出符号权限。避免按 Rust 私有符号名查找入口，也没有函数指针注册表。Rust 1.82 不支持最初尝试的关联常量引用静态存储，最终用 ELF 节分配避免引入额外共享可变对象和 Sync 承诺。

**取舍。** 首版显式保留全部 Frames，使 Clock 的状态由 4 B 增至 12 B。修正后按 `N > 1` 在类型中选择零或一个持久 Frames 表，单槽使用当前已检查的 SP，嵌套仍保存 Parents。底座再次常量校验维度。IA-32 栈区放在 BSS 头部以消除新对齐孔洞。外部无法再命名隐藏的 Machine、Arena 或调用原来的两个 unsafe 方法。新方案依赖 LLVM 集成汇编器、符号保留和当前链接脚本。升级工具链须重新验证。

**证据。** [对照报告](../../experiments/p1011/README.md)记录 44 项主机测试、5 项底座 Miri、30 项约束、6 项入口拒绝、18 组机器运行和两端下游替换、裁剪。核心 3016 → 3037 行。六个应用镜像仅按保守 crate 闭包估计的可信 Rust LCS 由 134–170 降至 57–71 行。Gateway 加载量增加 12/80 B。变化主要来自信任分类，不代表实际删除同等数量的不安全操作。未验证所有可能的安全调用序列。

## 第一阶段研究基线 A　P10.11 冻结

固定 `d85212af67ce1400627af3692886b7bcfcee352a`，替代早期 P10 作为后续增量实验的比较点。历史实验保留原口径。[综合报告](../../experiments/phase1/README.md)和[源文件、镜像清单](../../experiments/phase1/results/report.json)包含复跑入口。无生产代码变更。沿用同提交的宿主、Miri、约束及裁剪结果，仅新跑需要统一口径的部分。

- 按论文表 I 和原仓库映射十类职责。原样与修正 C++ 各三份重建散列相符。ARM 两实现和 IA-32 Rust 的三个业务流一致。独立 Air 工程 20 项通过。Gateway 双向替换 FIFO 存储，保留等待路径，两个正例输出不变，两个缺失接口反例拒编。只改变一个选择点能隔离替换引起的变化，不以构件数量替代可组合性。
- C++ 复用层 10791 行、Rust 3037 行。相对本地运行修正 C++，Monitor、Actuator、Gateway 的 Flash 分别减少 907、726、368 B，非栈静态 RAM 分别减少 148、161、36 B。内核栈预算多 1024 B。活动栈独立峰值之和变化 −12、+36、−268 B。P11 以后同时记录联合峰值，不能把不同任务不同时刻的峰值当作同时占用。
- 将计时和指令采样分开。用设备寄存器访问作为共同边界，不在被测内核添加探针。Gateway 两版各 1000 次回环和 1000 次插桩请求，组间交替次序。回环中位各胜五组，客体指令中位 3023 → 3980，接收段增加 434 条。后续优化先分解接收路径，不以减少权限检查换取指令下降。
- IA-32 三份加载量与旧记录差 12、12、16 B。增长 8 字节的构建路径使三份加载量各增 24 B，BSS 不变。后续比较固定路径长度，独立保留 ELF 摘要和行为证据。未重现论文完整工具链和 Fast Models 时间，未测任意组合或最坏时限。

## P10.12　Actuator 活动栈优化

沿用 P10.11 冻结基线，保留原始数据。优化后版本独立记录于[专项报告](../../experiments/p1012/README.md)。本轮只改底座的安全发送封装、共用事件端口及 Actuator 接收函数的内联选择。

**设计。** 将已知的数组长度保留到栈缓冲创建点，令编译器按 8 B 消息特化。两个发送入口共用内部实现，通用入口仍按 32 B 分块。编译期检查定长范围，实际传输继续验证调用者的栈窗口。将中断和完成路径共用的 drain 内联，避免手工复制两套接收逻辑。没有把阀门协议、消息长度或事件策略引入可信底座。

**实验。** ARM 活动栈按内核与任务独立峰值求和，96+240 → 96+176 → 72+176 B，Flash 2330 → 2144 → 2096 B。Monitor 活动栈也下降 24 B，Gateway 不变。核心增加 8 行、接线增加 1 行，未新增 unsafe。两端三应用业务流通过，IA-32 启动地址随镜像布局移动，增加符号核验。两端均验证发送入口按需裁剪与非法长度拒编。静态栈预算保留，不能从有限观测推导可缩减的安全栈下限。

## P10.13　统一任务发送入口

[对照报告](../../experiments/p1013/README.md)及[上一轮可还原差量](../../experiments/p1012/production.patch)。本轮从双入口收敛为 `write`。将 Output 放在已有私有 port 内部，只提供数组与切片实现。让类型保留长度信息直到静态分派，1–32 B 数组按 N 特化，较长数组回到切片路径，空输入无操作。保留同一个受检分块实现。事件端口无需知道底座缓冲区阈值。没有引入额外的安全凭证或策略配置。

**代价与取舍。** 核心 3045 → 3058 行，增加一个 trait、两个函数和一个常量分支。两端三个应用原始响应、镜像加载量及 BSS 不变。ARM 活动栈不变，Actuator 仍为 248 B。两平台五种测试程序对照表明，多种长度同时特化会增大部分镜像，混合 P2 增加 311 / 256 B。保留显式切片作为共享通用路径的选择。

**验证发现。** IA-32 服务程序不再保留完整的 P7 WORKER 连续字符串，实际 UART 仍完整发送。原先将字符串布局作为功能存在的必要条件导致误报。改为核对输出和三个代码标记，精简时钟镜像继续排除全部标记。新增发送路径的正反裁剪检查和外部错误类型拒编。

## P10.13　P11 前五项补充实验

冻结 `5a6c8c7e`。[对照报告和复现命令](../../experiments/compare/README.md) · [原始数据](../../experiments/compare/results)。未合并 P10.14。独立构建原样与运行修正 C++ 各三份，哈希全部一致，Rust 三镜像与 P10.13 一致。

- 组装成本按职责切片计 105 / 107 / 143 行。按节点完整接线去重共 452 行。表 VI 未提供逐行规则，两个口径分别保留。Buddy 用 ARM 目标符号尺寸，按叶数统一最大阶和层数。两版完整对象在 3–12 层等大，图 8 的 Linux 线仅按论文公式计算。
- 同一应用 Port 接入事件组和信号量，主机桥接 EMPTY 到 CoAP。四套三板闭环各 62 次收发。Zephyr 默认栈预留超出 8 KiB，统一在 LM3S6965EVB 比较。811 交叉检查中 C++ Gateway 联合峰值有变化，独立峰值和相同。
- Rust 比运行修正 C++ 少 1075 / 960 / 368 B Flash，独立活动栈峰值和少 36 / 52 / 268 B。内核栈预留多 1024 B，三者含栈预算均较大。保留原预留，不按观测极值缩栈。
- 计时与指令跟踪分开。四系统各 1000 次 RTT 加 1000 次指令测量。Rust 与 C++ 中位 RTT 4.066 / 3.967 ms，逐组各胜五组。首读到末写 4081 / 3143 条，存在额外搬运和服务调用。未据此扩大可信接口。
- [离线审计](../../experiments/compare/verify.py) 复核布局、轨迹、闭环、性能统计和源码计数。数据支持指定负载的资源与实现比较，未验证任意构件组合，也未从头复现作者 Fast Models 环境。

## P10.15　组装接口易用性

[测量报告与示例](../../experiments/p1015/README.md) · [工作量](../../experiments/p1015/results/cost.json) · [替换与拒编](../../experiments/p1015/results/probe.json)。P10.14 仅在独立分支保留，本轮从 P10.13 开始。

**设计取舍。** 借鉴原版事件组装器和服务映射器。将两个节点一致的单帧启动放进系统侧 event_port，节点声明握手号、深度和时钟选择。放弃额外的通用 Node trait 和 Board 包装。handlers! 仅生成 7 个事件入口和共同的完成调用，注册及重绑定保持可见。Gateway 的 dispatch_to 复用既有 dispatch_with。保持原有手写和注入接口。没有让机器底座认识应用。

**结果。** 三节点专用内核接线 291 → 256 行。共享内核接线增加 15 行，合计去重 323 → 303 行。计入完整共享开销，Monitor 和 Actuator 各多 2 行，Gateway 少 9 行。核心和系统接线合计净减 21 行，增加 1 个宏。保留 Actuator 原完成逻辑，避免与接口简化无关的 ARM Flash 增长。45 项主机测试、六个目标镜像回执、三份 SP 重放、两平台队列替换、拒编与路径标记通过。两平台加载量、BSS 及 ARM 实测活动栈与 P10.13 相同。

## P10.16 通用陷入分派与同步定长接收

基线为 P10.15 `23af5d17`。沿用[表 VI 逐行审查](../../experiments/p1015/TABLE-VI.md)，见[对照、原始记录及复现步骤](../../experiments/p1016/README.md)。

- 参考原版 Dispatcher 的映射与调用分工。`tt-modules` 保留与机器无关的 Dispatcher，`tt-composition/machine` 在已有 Policy 入口上按需接入 `Routed<T>`。关联类型 `Key: TryFrom<u8>` 直接复用系统服务枚举，免去重复维护服务号清单。事件投递结果统一转换成机器动作。Monitor、Actuator 保留各自的调用者检查和事件顺序。Gateway 仍直接实现 Policy，异步等待和缓冲区归属留给第二阶段。
- 原版 PL011 等待收满指定长度。本轮保留数据暂缺时返回的行为。`FrameReceiver<N>` 用定长数组保存半帧，读字节和解码由两个闭包传入。系统侧 Input 决定长度 8 和协议，解码器只在整帧到齐时同步借用数组。无需再定义驱动 trait 或延长借用到下次接收。
- 49 项主机测试、两个编译失败用例、ARM 和 IA-32 六个常规镜像及八个交叉替换镜像通过。独立标记构建核对未选路径裁剪。复核脚本改用 P10.15 的栈地址基线，IA-32 两个事件节点启动地址随布局移动，按 ELF 校验后业务回执一致。
- Monitor、Actuator、Gateway 的实质组装行数分别从 76/84/98 到 64/69/98。共享代码只计一次为 225→212 行。收益集中在共享接线，Monitor 独有代码反增 2 行。核心与系统源码合计 3506→3560 行，分支计数 179→180，unsafe 行仍为 43。
- 按上述节点顺序，ARM Flash 变化 +4/−22/0 B，IA-32 文件加载字节变化 −48/+16/0 B。两端 BSS 和预留栈不变。ARM 两事件节点活动内核栈各减 8 B，任务栈峰值不变。结果仅覆盖当前负载。

## 第一阶段最终冻结 · P10.16

冻结提交 `d80a3031f2699240b89328933f01878217915f26`，本地标签 `phase1-p10.16`。P11–P20 以此为起点。见[综合报告与复现步骤](../../experiments/final/README.md)、[输入摘要](../../experiments/final/results/inputs.json)及[离线核验](../../experiments/final/verify.py)。冻结后仅新增验收工具和证据。

1. 在空目录用 git archive 导出，主机与 Miri 各 49 项通过。早期构件脚本依赖 target_table.py 和 P3 的下游测试入口，初次导出不全，补齐清单后从空目录重跑 P4–P7。旧依赖检查改为在副本中允许 machine 引入 tt-startup，并单独核查默认依赖图。保留 P9.5 历史编译对照。
2. ARM 与 IA-32 完成启动、寄存器、系统调用、服务、线程与事件、三应用、仓库外 20 种构造及 8 个混合镜像。C++ 复建 6 个 ELF，动态比较用经修正的 3 个。3 轮联动每边 62 条消息，只有启动载荷中的栈地址不同。保留原始消息，先按 Rust ELF 核验地址，再做业务比较。
3. 经复核，实质组装行数 C++ 136/144/136，Rust 64/69/98。ARM Flash 为 2194/2074/3896 B，非栈静态 RAM 80/64/232 B。按 Monitor、Actuator、Gateway，活动栈独立峰值之和 360/240/1024 B，本地修正 C++ 为 404/300/1292 B。Monitor 比论文高 68 B。Rust 内核预留多 1024 B。IA-32 路径长度敏感，三处嵌入路径共放大 3 倍，归档保留等长基线与加长对照。
4. Gateway 4000 个正式样本离线复算。Rust 末读至末写中位数多 523 条指令，主机 RTT 十组各胜五组。分开归档无插桩时延、指令与 SP 轨迹，避免把模拟等待误作内核耗时。P10.14 保持独立。静态拒编、Miri 和本轮替换证据均不替代第二阶段资源契约。

验收通过范围限于报告中的构造与负载。后续以同一工具链、同长路径、同一输入和指标分别比较，不混用各历史优化轮次的最优数值。

## P11　必要性反例与强对照

按 [71377a41 工程方案](P1-P20.md#phase2)进行宿主验证。见[实验报告](../../experiments/p11/README.md)、[可复现结果](../../experiments/p11/results.txt)。未改动 P10.16 生产代码，E1 只从固定提交导出。离线复核 E1 既有性能样本，未重新计时。

- 先查已有拒绝，再改变一个前提。P10.16 拒绝其他线程读取，E1 拒绝半帧和未复用时的重复领取。E1 私有池扩展到延迟领取后，旧槽号可取走新值。只换 FrameSink 的完成条件，Readers 首次唤醒从 32 B 变为 1 B。两个迁移探针分别检查移除无效和撤销过早，均为受控注入。
- 集中式和手写局部协议共用同一事件流和顺序规范。联合状态去重后 17 对、340 项转换，均无偏离。首次清理取消状态不彻底产生两个额外状态，已修正。拒绝时同时比较结果与完整状态，定位了队满丢值和重复领取等四项首个偏离。19 步恢复用例只提交 B 一次。
- 结论限于接口无法强制所测行为条件。两种强对照已经足够处理本轮协议，统一契约需在可替换性、自动回退和复验成本上另行取证。P12 首先分离身份票据、写入权与消费者权限，保留原有拒绝项。P15 复用参考关系及贯穿用例，不为各版本重复造夹具。

### P12　资源身份、写权与批量交付

- [实现与实验](../../experiments/p12/README.md)沿用 P10.16 逐字配方，新增 `boot,batch`。将 E1 的槽号拆成可复制定位信息、一次性 Writer、永久 Receiver。域、容量、帧长由类型携带，同型实例及同槽复用分别由借用地址和不回绕代次识别。无需全局身份表。
- 签发时从真实调用者选槽，服务参数只携带代次。完成条件从 Sink 收回 ReaderSet。用关联常量 EMPTY 初始化不可复制的槽数组，逐字路径不带批量池。审计曾将同名 bind 当作启动残留，将职责明确为 attach 和 caller_slot，保留旧审计规则。
- 下游 1 正 8 负、宿主与 Miri、两平台逐字/批量/Linked 探针。每镜像 9 帧回执一致。相对同轮逐字，批量 ARM 指令 49264 → 40271，联合活动栈 1000 → 1032 B，ARM Flash +336 B，IA-32 装载文件字节 +288 B，两端 BSS +48 B。保留两种配方供按需选择。底座未改，上层展开无新增 unsafe。
- 结论限永久任务和 CPU 写入。无凭证时隔离槽，耗尽停止。P13 继续区分逻辑资源权与真实设备入口，P15 再处理取消和最后写入。

### P13　设备权限与可信边界

- [权限路径与实验](../../experiments/p13/README.md)。沿 install! → Machine → 两端向量与保留服务 → Policy → 应用接口核查访问关系。P12 的 Context.read 可在下游导出，greet 也暴露可复制发送指针。两处改成调用期可变借用，在签发点限制权限，未新增硬件操作或运行时设备表。
- 接收回调用栈上借用，Input 可顺序重借，服务仍能排空积压数据。Routes::tick 只收到当前槽号，验证同一事件可通知两个订阅者而不消费 UART 字节。任务态 write 保留共享语义。授权策略、服务入口、具体依赖和重导出共同决定权限边界。
- 两平台八个业务镜像、两个错误调用者探针、四个嵌套事件与抢占探针通过。临时副本才读取中断状态。验证了已运行路径的恢复，未覆盖任意嵌套硬件中断。下游借用反例、依赖及展开审计见归档。
- 历史 IA-32 归档有 8–12 B 差异，采用相同源码路径、分开构建输出的配对实验后，八组 .text 哈希、装载大小与 BSS 均一致。底座仍为 993 行、unsafe 计数 43。当前配方零堆分配。P14 继续验证调度与最后访问，设备停写仍待 P15。

### P14　类型状态与两个迁移验证

- [实验与复验入口](../../experiments/p14/README.md)。Writer 满帧才交出 Complete，短帧返回原写权。完成和对外发布分开，一步发布复用同一路径。凭证遗失保留占用。
- 调度迁移采用按需选择的 Checked。域借用加非回绕序号区分任务实例，策略只提名。接纳、撤销和轮转在快照上试做，逐项比对顺序再提交。对原移除无效反例，试探能在首次接纳时发现问题。代价为成员账本和快照，不要求所有 Multi 配方支付。
- 栈迁移采用 Workers 和只在机器提交点出现的 FrameCommit。先撤销资格，再等待最后保存及清除恢复入口，最后一次性取回 guard。使用 ManuallyDrop 防止控制器丢失触发提前释放。物理窗口由底座保管，逻辑分配器仅管理自己的额度。两端均验证第一代挂起撤销、第二代原位重新启动并退出。
- 下游 2 正 10 负，宿主及定向 Miri 各 12 项通过。旧九线程和批量 Gateway 回归通过。底座增加 25 行 Safe Rust，unsafe 计数仍为 43。P13 六组原配方的 IR 审计装载量、BSS 和可信 LCS 均未增加。P15 仍须为独立设备写入取得停写事实，不能复用 CPU 任务退出回执。

### P15　Sampler 主场景与 Full 基线

- [实现、边界与实验](../../experiments/p15/README.md)。在 P14 有界池上增加串行 Endpoint、独立写权 Channel 和 Full。业务应用只处理输入字节和有界结果，系统安装两个 CPU 任务。原 Gateway 保持逐字与批量配方。Sampler 迁入原生 Cargo 工作区，历史 system.toml 不参与这条接线。
- 关键设计是将等待结果、停写事实和提交资格分开。取消与完成竞争同一个 Endpoint。暂停点仍可能持有写权，REQUEST_STOP 必须匹配实际代次。完成只封存，give 或 abort 消耗唯一凭证，管理者随后才确认归还。通知位置保留到成功提交，消费失败不需要重新争抢通知位置。确认丢失只查询确认，不重做消费。
- [P11 原输入](../../experiments/p15/results/replay.txt)19 步均一致。独立顺序模型对每槽两代、单项通知的单槽和双槽场景分别枚举 55、2989 个状态，合计 78429 条边，未观察到偏离。宿主 13 项、定向 Miri 3 项、下游 1 正 6 负均通过。两端实际任务在同槽复用后拒绝 A 的迟到完成和停写命令，B 经通知满、消费失败后仅交付一次 3300 mV。批量 Gateway 九帧回归通过。
- 底座及 composition 源码未改。Full 的额外开销由选择该协议的配方承担。证据限确定性超时注入和独立 CPU 写者，不包含 DMA 停写、任意消费端副作用或所有调度交错。P16 用相同输入、容量和失败语义比较保护选择，P19 再测同功能成本。

## P16　按构造关系选择保护

- 从 P15 `46f63455` 接续。[Sampler](../../systems/sampler/src/main.rs) 只绑定 Port 和 Mode。[选择规则](../../modules/src/services/full.rs)以受限关联类型选择记录布局。Full 用 All，Auto 通过提供者推导，Manual 显式指定合法存储。Split 可分离发布和归还，不能配 InSlot。外部可换生产逻辑，不能自报裁剪资格。
- 工程关键点是从私有池的代次上界取得未使用的封存值，同时把请求身份移至稳定的槽状态字。零大小记录地址不能区分两个通道。保留唯一的就绪实例表，普通队列没有域和代次信息。未引入组装授权清单或通用优化器。
- [实验与复验入口](../../experiments/p16/README.md)。1 正 6 负编译、14 项宿主、5 项 Miri、原 19 步和两种布局各 78429 条模型边通过。Manual 与 Auto 由关联类型和加载内容核对。两端四组均通过。Split 的延迟归还在宿主实际暂扣回执，目标端立即确认。
- ARM Flash 与 IA-32 加载文件相对同版 Full 分别下降 40 和 32 B，ARM 对齐后静态 RAM 仍为 40 B，联合峰值 664 B。相比 P15 仍多 116 和 160 B。证据支持这一条构造关系下省去重复记录，尚不支持普遍减小镜像的结论。后续混合配方沿用 P17 分工。

## P17　四种资源操作方式与混合系统

- 以 P16 `7fada97b` 为输入。[混合配方](../../systems/mixed/src/main.rs) 参考 N30 混合下游，复用 P15 Endpoint、P16 Channel 和可选池。新增 [inline 和 ClosedSession](../../modules/src/services/local.rs)，由 [Pipeline](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/mixed/src/lib.rs) 单独绑定业务队列和校准函数。只有日志使用外借，Gateway 原逐字和批量路径未改。
- 接纳和提交各有一个失败窗口。Endpoint 的 resolve_if 先核对标签，入队成功才清除。控制会话在日志预留成功时才提交，失败保持原编号与数值。两个阶段无需额外通知表。传输容量与归还策略分别绑定。
- [独立写者](../../systems/mixed/src/journal.rs) 在封存后切回管理者。初版将 BEGIN 调用返回误作跨任务回执，首代 0 掩盖错误，次代 4 暴露问题。改为管理者显式读取封存标签，底座保持不变。保留同槽连续两次写入作为验收。
- [实验记录](../../experiments/p17/README.md)。1 正 6 负编译、6 项宿主与定向 Miri 3 项通过。两端混合系统均完成迟到拒绝、满队列重试、日志占用重试、80/22 控制及两次日志确认。关闭日志只查镜像，两端均移除 8 B 日志对象和写者入口。单独替换 Jobs、Stage 和日志端口使用宿主对照，未重复已有性能实验。

## P18　独立替换与重新验证成本

- 从 P17 `b6f0fe93` 接续。[Full](../../modules/src/services/full.rs) 原来直接绑定连续池和单项通知。先净增 39 行，用私有字段的 Lane 将接收者与归还记录配对。Notices 允许替换单项队列的接纳与存储，是否已占用、当前身份和交付阶段仍由 Full 掌握。这一轮没有修改机器底座或原子池。
- [仓库外工程和实验报告](../../experiments/p18/README.md)。每次只改一条模块绑定，固定业务和 19 步轨迹，分别实接生产者、池存储、通知队列、消费者和独立集中服务。完整服务独立维护签发与验证，按配套替换验收。共享 Pool 的实现不属于本轮整体替换对象。
- [离线复核](../../experiments/p18/results/summary.json) 五次正常替换由全量 50 项减到 30 项，人工表 29 项。五个故障、18 个失败用例对全部命中，服务替换多选 mailbox。只有在新帧已封存后再次注入旧完成，才检出放宽代次比较的故障，保留 cancellation 作为 19 步之外的补充。故意删掉 S3.commit 到 pressure 的映射后漏掉一个失败用例，恢复后重新覆盖。
- 可支持的结论限于减少该集合相对全量的复验范围。依赖图仍需维护 44 条关系，直接表 29 条。三组子集复用已编译程序，启动和缓存影响计时，不能据此推断人工工时或稳定加速。后续未知依赖回退全量，选择器不授权运行时保护裁剪。
- 1 正 6 负编译、定向 Miri 5 项、默认 Full 78429 条模型边及两平台混合日志路径均通过。日志开启时 ARM 文件 9732 B 不变，IA-32 增 24 B，.bss 和栈预留不变。五类替换为宿主实接，两端回归覆盖共用路径。

## P19　端到端负载、性能与资源归因

- 基于 P18 `ab93e24e`。[四个新增系统入口](https://github.com/le-monde-bleu/tinkertoy-rs/tree/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/workloads/src) 将 Pipeline、Lifecycle、Thermal、Edge 接入现有工作区，与三个浇水配方和 Sampler 共八个配方。复用 P17 的流水线、P15 的请求管理和原有事件分派。以一次性告警回执约束风扇，用上轮控制结果生成下轮传感器输入，避免只打印预定输出。两平台均得到关、告警、开、关，最终两槽空闲、零隔离。超时与传感器为确定性模拟，嵌套事件为软件抢占，独立写者由双任务 Sampler 验证。
- [对比报告](../../experiments/p19/README.md) 固定 Gateway 三个版本，九帧 SVC 从 103 降到 34，ARM 首读至末写中位数 4081 降到 3020，Flash 多 324 B。相对 E1 多 172 条，增量集中于接收。宿主 RTT 无稳定改善。
- Sampler 用临时服务替换保持同一调用轨迹，两种手写对照各通过 78429 条模型边。Auto 与 Manual 两端加载内容逐端一致。相对 Full 仅省 16 B ARM Flash，未观察到提速。相对集中式多 1012 B Flash 和 200 B 联合活动栈。主函数减栈量解释活动峰值差，不能全部记为状态表。局部手写执行计数最低。
- [复核入口](../../experiments/p19/audit.py) 复算 6000 条样本和 13 份 ARM 跟踪。布局探针独立编译，测量镜像不加字段。可信底座和通用构件未修改。沿用 P18 不变路径的 Miri 证据，未重跑历史版本全矩阵。P20 干净重建时先比摘要和测量条件。

## P20　干净重建与研究验收

- [验收报告](../../experiments/p20/README.md) 以 P19 `1a8a20fe` 为产品输入。对固定 Git 对象导出源码、空 target 构建和仓库外独立工作区分别取证。没有改产品代码。主机 71 项，Miri 70 项，唯一差集 bounded_full 在宿主穷举 78429 条模型边。最初将穷举也送进 Miri，耗时重复，主动停止后改为分层验证。修正多行统计漏计，按测试名和套件总数交叉核验。
- ARM QEMU 和 IA-32 v86 各 9 条底座与混合回执、8 个主配方加逐字 Gateway、10 次仓库外配置运行。原先只检查关日志产物，本轮补充两端实际启动。权限 8 正 41 负，另按原有套件核对属性、调度、内存、服务、启动和执行模型。底座及 composition 与 P14 一致。
- [两端重建](../../experiments/p20/results/boards.json) 中 ARM 八个主配方与 P19 ELF 分别相同。IA-32 的绝对路径改变了加载内容，不能用文件哈希直接判断回归。配平目录长度后复现八个配方的分节和占用，[五方案](../../experiments/p20/results/paired.json) 计数也相同。第一阶段 4000、P19 6000 条历史性能样本分别复算，未重复计时。
- [替换复核](../../experiments/p20/results/replacement.json) 仍为 50 → 30 项，人工表 29。主张限于所选关系的权限、最后访问和提交约束，依赖不全会漏选。集中式占用更小，局部手写计数最低。Auto 与 Manual 同载荷，较 Full 省 16 B ARM Flash，未证明时间收益。阶段验收结束，保留这些负结果和可信假设。

## P21　系统组装层显式选择与独立替换

- 接续冻结 P20 `f1be1470`。[设计、结果和复验方法](../../experiments/p21/README.md)。参考 C++ ThreadScheduler.hpp 和两个 EventScheduler.hpp，将选择放在配方入口或其专属文件。[Gateway 的 threads.rs](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/threads.rs) 复用 Schedule、Handle、Fits 和零状态事件路由，显式区分就绪队列、接收等待队列。旧 ReaderSet、Readers 名称保留，Controller::new 可注入独立实例。
- Monitor、Actuator 各选注册表和事件类型。Thermal、Edge 单独构造告警注册表，共用确认协议。Pipeline、Sampler 通过 Startup::State 分离交接策略，Lifecycle 选择队列与候选函数。保留受检成员、最后访问回执、不可复制交付以及同步告警所需的调用顺序。没有为零堆应用配置额外分配器。
- 第一轮复制时间戳可能让 Cargo 误用缓存，弃用该对照。在同一路径移开旧 target 后重建。两端默认和逐字共 18 次，10 种替换各跑两端，另有 2 个编译拒绝、20 项宿主、9 项定向 Miri。[重放结果](../../experiments/p21/results/summary.json) 中入口 721 → 675 行，计入配方依赖并去重 1033 → 1092 行，控制关键词 76 → 77。收益是选择边界更清晰，未降低完整维护量。
- 接收时先查队首再按片读，避免逐字节反复查队首，异常时不消费输入。批量 Gateway ARM Flash +240 B、IA-32 文件 +114 B，联合活动栈仍 1032 B。其余七个主配方两端文件量不变，默认 .bss 和栈预留不变。替换数组就绪队列节省静态空间但文件明显增大，留作实验。未重测执行性能。

### P21 后续整理 · 实验依赖归档

- 以 `05dd3a21` 为迁移前基线。将 24 个文件按原相对层级移入 [experiments](../../experiments/)，包括测量工具、IA-32 桥接、RTOS 对照输入和历史契约证据。产品源码、Cargo 清单和已归档数据保持不变。
- 当前脚本从新位置读文件。P1 和 phase1 按固定 Git 对象读旧路径，RTOS 驱动仍在临时根目录读取 `rtos/`。保留版本与哈希检查。P10 的输入清单绑定旧 Cargo.lock，复验使用 `c8ce7c15` 的产品快照及迁移后的验证器。
- 独立临时构建目录完成 72 项主机测试和 ARM、IA-32 全工作区二进制构建。IA-32 Gateway 通过共享 v86 启动并返回串口就绪字节。核验 RTOS 适配代码生成，离线复核 P10、phase1、compare、P10.16、P19 和 P21。未重新采集性能数据或重跑 Miri、完整模拟器矩阵与第三方 RTOS 构建。
- 清理本地 Cargo 缓存，保留 target 下 P9.5 和 P9.6 的 9 份记录。复验命令见[项目首页](../../README.md)。

## P22　八个独立系统组装工程

- [工程与实验报告](../../experiments/p22/README.md) 以 P21 整理后的 85fa0f2d 为基线。将三个组装包拆为八个同名系统目录，各自拥有 Cargo 清单和 src/main.rs。保留 Rust 原生组装和 install!，未增加运行时注册或另一套启动入口。框架、应用、底座及链接脚本无变更。
- [Gateway 入口](../../systems/gateway/src/main.rs) 先列出接收、服务表和启动配置。[调度配方](../../systems/gateway/src/lib.rs) 与 [接收控制器](https://github.com/le-monde-bleu/tinkertoy-rs/blob/2c21c037f215369eeb0142276b185beb8dc5597b/systems/gateway/src/controller.rs) 分离，使宿主测试直接构造与实机相同的类型。Gateway 依赖从三个应用库减至一个，也无需引入 tt-composition。
- Wire、Stages 是无启动入口的共享库。需要引用上层配方的 event_port 与 alarm 用显式路径引入，避免为两个小适配器再设计公共抽象。Edge 复用三份应用业务库，系统之间没有启动或 Cargo 依赖。[八次独立构建](../../experiments/p22/results/isolated.json) 在最小工作区逐个验证。
- [统计](../../experiments/p22/results/summary.json) 中入口 675 → 677 行，系统侧去重 1092 → 1093 行，控制关键词 77 不变，清单 113 → 187 行。拆包改善选择和依赖边界，代价是清单维护量增加。
- 直接与归档比较时未改动的 Sampler 在 IA-32 也出现差异，因此改为同绝对路径移开旧构建后配对重建。ARM 逐字 Gateway 的 .text +4 B，八个常用配方含批量 Gateway 均持平。IA-32 文件量 −8 至 +12 B，差异在 .rodata。两端 .bss、栈预留和池容量不变。
- 72 项主机测试、两平台 18 次运行、20 次替换和 2 个编译拒绝通过。P21 及之前的布局相关实验应在对应冻结版本重放。当前入口和复核命令见[首页](../../README.md)。

### P22 补充评估 · 原版 C++、FreeRTOS、Zephyr

- [评估与复现](../../experiments/p22-eval/README.md) 以 c6d4740e 为输入。保留原 C++ 及运行修正版各三个 ELF 的哈希，复用 P22 业务库和协议构建两套 RTOS。比较端口和测量工具留在 experiments，不改变内核工程。
- 统一 LM3S6965EVB，四系统加 P22 逐字对照。每套闭环 62 条收发事件。13 个运行镜像各取三轮栈轨迹。FreeRTOS Actuator 的独立和为 712–752 B，归档范围和中位数。批量 Gateway 的独立和比运行 C++ 少 236 B，联合峰值多 20 B，RAM 预留预算多 1036 B。不能用一个指标代替另外两个。
- [Gateway 性能](../../experiments/p22-eval/results/gateway.csv) 每套 10 组各 100 个请求，分别测 RTT 和指令。批量相对逐字多 568 B Flash、48 B 非栈 RAM，全窗中位 3692 → 2604 条。比运行 C++ 少 15.4%，高于两套 RTOS。RTT 未观察到稳定优势。不能将异步等待误判为纯计算成本。
- 栈离线校验初版未计跟踪尾部的 8 B 指令计数，改用既有 replay 同时核验 32 B 记录和尾部。通过后保留压缩轨迹、原始时间和指令分组、配方统计、两端链接审计及可离线交互的图表。P22 原有八个独立构建、18 次两端运行和 20 次替换复核使用原记录。

## P22 后续 · Gateway 批量默认借用

从实验 2028db0e 选取生产代码与验证。保留 boot 逐字，boot,batch 默认作用域借用，boot,batch-copy 先复制再归还。借用与复制共享一次身份和发布校验，解析器只依赖稳定的按索引读字节接口，三条路径无新增运行时选择。三个生产 Rust 文件有效行 368 → 413，控制流关键字 26 → 31。

相对旧批量，借用版 Flash +124 B，联合活动栈峰值减少 144 B，非栈 RAM 和预留栈不变。指令中位数 2606 → 2546（−2.3%），10 轮有 9 轮较低，RTT 仅 5 轮较低。没有稳定的端到端提速。同解析器下由复制切换到借用，Flash 减少 74 B，联合峰值减少 48 B，指令中位数减少 82 条。其余 96 B 栈差异来自换用新解析器的复制路径，包含编译器布局影响。

逐字版共用新解析器，Flash +174 B，联合峰值和静态 RAM 不变。全窗指令中位数减少 91 条，但接收段中位数从 624 变为 516，转换段从 2579 增至 2593。各段独立取中位数，不能相加推断全窗。接收包含等待，无法据此认定逐字解析变快。保留一个解析器避免维护两套协议语义。

52 项宿主测试、6 项 Miri、1 正 5 负编译用例、两平台三种配置回执和可信边界检查通过。离线核对镜像、18 份栈记录和分轮样本。见[复现方法与结果](../../experiments/p22-delivery/README.md)。

## P23 · 通用异步请求、Dispatcher 适配和事件服务

[对照报告、逐行清单和复现](../../experiments/p23/README.md)。以 2c21c037 为基线，保留 Gateway 的借用、复制和逐字交付。只重测受影响的三个系统。项目内分工如下。

- [Requests](../../modules/src/services/requests.rs) 从 Gateway 提取，槽位、读者、帧长为常量泛型。L 和 R 分别传入并静态断言 L=R+1，避免不稳定的泛型常量表达式，也避免给空闲槽保留一帧。用 u8 记录实际到达字节数。逐字整除约束只在读取整字时生效，三字节池模式仍可用。只对调度事件和队列能力设限。
- [Gateway](../../systems/gateway/src/lib.rs) 使用工厂函数选择两种队列与调度器。原本依附于本地 Controller 的 Default 在抽取后受孤儿规则限制，因此保留类型别名并改为 readers()。无需为 Default 增加包装类型。服务表选择具体服务号、池实例和允许补读的成功调用。boot 增加可选 composition 依赖。旧依赖检查遗漏 machine 到 tt-startup 的可选边，且中文路径经系统编码送给 rustc 后失败，已校正并复验七个模块及三个拒绝案例。
- [机器适配](../../composition/src/machine.rs) 复用既有 Table 和 Events。分派时不能仅凭返回 0 触发读串口，逐字数据也可能为零。事件完成后用 Option::or_else 延迟补读，避免抢在排队事件前消耗下一帧。Monitor 和 Actuator 分别选择不补读与补读。设备协议、路由号、授权和阈值仍由系统决定。
- [成本](../../experiments/p23/results/cost.json) 与上轮差分基线对齐。三节点批量投影 259 → 180 行，全路径 295 → 192 行。Monitor 派生 Actuator 新增 35 → 31 行，派生批量 Gateway 新增 122 → 51 行。八个系统非空非注释源行减少 152，框架增加 209，合计多 57，控制关键词总数仍为 309。没有测量工时。
- 两平台 10 组对照，10 个替换镜像，3 个构造拒绝，77 项宿主和 13 项定向 Miri 通过。ARM 的 Monitor / Actuator 节省 16 / 22 B Flash，Gateway 多 12–16 B。IA-32 文件字节均减少。数据节、BSS、任务栈预留和池大小不变。没有修改应用和可信底座。

## P24 应用运行流程与系统接线

以 P23 9f2c465d 为基线。[逐项审查及复现](../../experiments/p24/README.md) 保留两个目录。Monitor、Actuator 已经通过端口隔离。Gateway、Pipeline、Lifecycle、Thermal、Edge、Sampler 的业务循环或消费决策回到应用。设备、任务 ABI、凭证与资源故障注入留在系统。通过八个不链接内核的应用测试检验边界。

- Pipeline 用显式可变参数顺序复用同一管道。共享示例 Pipeline::act 只返回提交结果，去掉温度判断，Mixed 和阶段测试同步迁移。Thermal 决定是否告警，系统提供抢占和取回。Gateway 把处理和发送分开，让输入视图先结束。
- [统计](../../experiments/p24/results/cost.json) 三节点独立和增量组装成本不变。八系统 955 → 941 行，控制流 61 → 54。连应用计 1210 → 1289 行，控制流 85 → 87。新增入口与适配有成本。
- [两平台](../../experiments/p24/results/resources.csv) 20 对运行结果一致，另验 14 个替换与混合配置。主机 77 项，定向 Miri 13 项。调整断言后 Thermal、Sampler 镜像缩小，Edge 增加 508 / 512 B。状态、栈预留和池大小不变，未推断动态栈。

## P25 断言审查与 Edge 镜像优化

P24 2bb2135c 为基线。[审查与复现](../../experiments/p25/README.md) 覆盖五个源码目录。默认 boot 执行示例，boot,acceptance 额外编入 30 处验收断言。没有全局关闭断言。保留每次写入、发布、停写、确认、回收和设备调用，避免在关闭调试断言时丢掉表达式副作用。Smoke、Mixed 继续独立构建。

- [Edge 消融](../../experiments/p25/results/ablation.csv) 两平台共 22 项。固定 P24 负载只改变系统入口的比较诊断就减少 4022 / 5061 B。强制应用 run 内联只改变 −28 / +32 B。不能把 P24 镜像增长完全归结于回调，也不能把共享格式化代码的节省按断言相加。Gateway 批量接收布尔断言多 44 / 56 B，已恢复原写法。
- [资源对照](../../experiments/p25/results/resources.csv) Edge 的 ARM / IA-32 从 12836 / 18106 B 到验收版 8898 / 13042 B，再到正式版 8170 / 11906 B。两端各 10 个正式配置、5 个验收配置和 7 个替换及混合配置通过。数据、状态区、预留栈、池大小不变。未测动态栈或速度。
- 应用开始输出实际值。Pipeline、Lifecycle 的 run 和 Sampler 的 retry 返回数值，Edge 更新日志标签。旧实验请在对应提交复现。保留共享的无堆十进制输出。框架 4402 行不变，八应用与系统合计 1289 → 1371 行，控制流关键字 87 → 94。
- [替代输入](../../experiments/p25/results/controls.txt) 14 项，主机 77、独立应用 8、Miri 13 项通过。

## P25 正式版四系统重测

[综合报告](../../experiments/p25-eval/README.md) · [离线图表](../../experiments/p25-eval/results/index.html)。冻结 586007ed，仅使用 boot 与 boot,batch。新建干净目录，从归档构建 P25、原样和修正 C++、FreeRTOS V10.4.3 和 Zephyr 2.7.6，统一 QEMU LM3S6965EVB 与串口负载。原样 C++ 仅作静态对照。各组 62 条闭环记录一致。复用现有驱动与重放算法，在归档中用 SHA-256 绑定本轮镜像，参数 p9、rust 只表示驱动内部的 P25 配置。

- [组装](../../experiments/p25-eval/results/assembly.json) 核对 P24 逐行清单和 P25 源文件一致后重计。公开 C++ 三节点独立定制 414 行，P25 逐字 179、批量 180、全部路径 192。RTOS 共用 136 行任务适配，各另有 52、27 行 C 接线，协议和构建配置分列。两者不属于同一组装工作量。
- [内存](../../experiments/p25-eval/results/memory.csv) Monitor / Actuator 的 Flash 分别 2178 / 2052 B。批量 Gateway Flash 4612 B，联合活动栈中位 936 B，含预留栈预算 6488 B。运行 C++ 对应为 4264、1012、5452 B。活动栈优势未转化成更小的静态预算。
- [性能](../../experiments/p25-eval/results/gateway.csv) 10 次独立启动、每次预热 10 条后测量 100 条。批量中位 2546 条，逐字 3680、运行 C++ 3131、FreeRTOS 2235、Zephyr 2146。批量少做逐字取回，代价落在收帧阶段。RTT 中位差不足以证明硬件提速。另测[事件路径](../../experiments/p25-eval/results/event-windows.csv)，Monitor 的定时与空闲差异不允许直接排名。
- 完成 16 个布局核对、39 份 SP 重放、5 组三板闭环、10000 个 Gateway 样本和 640 个事件窗口复核。实验没有改变生产代码。
