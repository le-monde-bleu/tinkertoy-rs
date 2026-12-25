# Rust 原生构件组装开发追踪

[工程方案](N1-N8.md) · [安全不变量台账](INVARIANTS.md) · [N1 数据](../../results/native/n1/) · [工具](../../tools/native/)

分支 `research/native-assembly` 从 R36 `6ab3f0e` 分出，方案提交 [3163621](https://github.com/le-monde-bleu/tinkertoy-rs/commit/3163621506386b2b7da7b274f1ff823229f87279)。N1 冻结旧路径，未修改运行时代码、SDK 或历史实验内容。新工具属于历史基线实验，后续系统包不能依赖 tools/native。

| 阶段 | 状态 | 验收对象 |
|---|---|---|
| N1 | 已完成，保留尺寸与哈希差异 | R36 构建、行为、Python 依赖和契约映射 |
| N2 | 已完成（Pipeline 默认配方） | [双端无 Python 独立构建与启动](N2.md) |
| N3 | 已完成 | [统一接口、外部队列与 ARM 解耦](N3.md) |
| N4 | 已完成 | [Lifecycle 原生配方、完整保护与回收验证](N4.md) |
| N5 | 已完成 | [异步资源契约与双端控制闭环](N5.md) |
| N6 | 已完成，限定受审配方 | [契约判定和证据失效](N6.md) |
| N7 | 已完成外部工程验收 | [八角色与独立下游](N7.md) · [接入教程](DEVELOPER.md) |
| N8 | 待实施 | 隔离构建与综合回归 |

## N1　冻结对象

[toolchain.lock](../../results/native/n1/toolchain.lock) 记录 Git 树、SDK 和链接文件的对象号、19 个固定输入及实测宿主。实现提交 2406e9d，归档提交 6ab3f0e。Windows 11，rustc/Cargo 1.82.0，Python 3.12.7，Node v26.13.1。共用 R36 已有工具链和参考依赖，未复用旧 target 的构建输出。宿主工具版本与摘要是复现实验的前提，锁文件本身不安装工具。

### 两类证据

| 项目 | 本轮结果 | 能支持的结论 |
|---|---|---|
| [R36 只读核验](../../tools/r36/verify36.py) | 1,443 项快照、4 张图、测量表复核通过 | 历史数据仍可读。历史 59 条回归、46 项 Miri 未在 N1 全量重跑 |
| [R34 判定重放](../../tools/r34/policy34.py) | 37 项诊断含 30 项拒绝，70 项来源，192 次选择含 76 次拒绝 | 冻结诊断、证据和必要保护判定。见 [诊断](../../results/paper/r34/diagnostics.csv)、[来源](../../results/paper/r34/pins.csv)、[选择](../../results/paper/r34/selection.csv) |
| [候选配置](../../results/native/n1/candidates.csv) | 双端 238 个计划请求，222 个通过，16 个按预期拒绝 | 计划级覆盖，包含角色默认值。拒绝均为共享多缓冲缺 Tagged，未将其计作镜像 |
| [模型负例](../../results/native/n1/negative.json) | 20 项与旧诊断一致 | 16 个配置约束和 4 个图错误，含缺失、环、重复状态归属和提供者冲突 |
| [本轮测量](../../results/native/n1/baseline.csv)与[交互](../../results/native/n1/traces.json) | ARM QEMU 和 IA-32 v86 各 17 次构建和启动通过 | 八角色默认各一次，三契约角色再各测 full、auto、manual。只代表选定输入，未测真机或统计性时延 |

### Python 依赖审计

[逐文件表](../../results/native/n1/python.csv)取 R36 Git 树的 169 个 Python 文件，含 SDK 4、tools 164、根目录 check.py 1。以 AST 记录静态导入，other_imports 同时含本地和第三方模块，不等于安装列表。以 SDK 实际调用路径划定构建边界，未声称穷尽动态导入。N1 新增脚本不参与 R36 计数。

| 命令或模块 | 实际责任 | 迁移决策 |
|---|---|---|
| [compose.py](../../sdk/compose.py) | new 创建包，build 创建临时 workspace、依赖、cfg、features、ASSEMBLY 和 cargo rustc 命令。run 另启动模拟器 | 固定系统包与 Rust 构造函数替代临时包。目标配置和 build.rs 仅传链接要求，模拟器独立 |
| [catalog.py](../../sdk/catalog.py) | tomllib、字段及外部依赖路径验证、入口与实现选择 | 依赖写进 Cargo，选择写进 system.rs。路径覆盖与选项合法性分开测试 |
| [component_model.py](../../sdk/component_model.py) | 提供者图、所有者、互斥条件、Lifecycle 源码生成 | 类型边、私有状态、构造前断言。复杂图校验保留在主机一侧 |
| [resource_contracts.py](../../sdk/resource_contracts.py) | 指定 --contracts 时才导入。匹配来源、对端和证据，决定保护 | 见台账。契约库启用和 SDK 证据检查是两个开关 |
| [build.py](../../tools/build.py)、[ia32.py](../../tools/ia32.py) | 其他历史构建入口，包含示例、实验 flags、C 对照及裸机链接参数 | 提取必要目标参数。不可让新 Cargo 工程间接调用它们 |
| 其余 163 个非 SDK 文件 | 在所查 SDK 构建链之外，包含其他构建、回归、历史对照、模拟器及绘图 | 保留实验用途，N8 通过无解释器隔离环境正向验证 |

默认 SDK 的 Python 闭包为前三个模块，契约模式增加第四个。四个模块只导入标准库和本地 SDK，tomllib 需要 Python 3.11 或更新。目标镜像不含 Python。IA-32 模拟需要 Node、v86 和 BIOS，ARM 用 QEMU，ELF 测量用 pyelftools，旧图表复核用 Matplotlib。GCC、Zig 和 C++ tar 属历史依赖锁，不能据此认定全部为普通 SDK 构建必需。

### 构件映射与默认值

[role-map.csv](../../results/native/n1/role-map.csv)逐项列出 38 个按角色计数的字段和 3 个条件路径字段。role 本身由系统包选择。native_target 是拟迁移位置。[plans.json](../../results/native/n1/plans.json)保留 16 个默认计划的依赖、目标、真实 cfg、生成文本、提供者、生命周期及资源。下表候选数按每平台计算。

| 角色 | 默认接线 | 候选 | 后续入口 |
|---|---|---:|---|
| Pipeline | sparse、fixed、scan、circular、bitmap | 32 | N2 直接调用 application::run，N3 替换类型 |
| Monitor / Actuator | full，分别可换 replace 或 fixed/replace | 2 / 3 | N3 事件绑定 |
| Lifecycle | 四级 lazy、轮转、抢占、两拍、FreeList、checked、count、terminate | 15 | N4 采用 model21 的命名样本，非全笛卡尔积 |
| Sampler | Tagged、Ring、共享两缓冲、slots | 48，拒绝 8 | N5 静态协议与端点 |
| Edge | 双客户、抢占、Tagged、Ring、slots | 16 | N5 Channel 与 control |
| Gateway / Thermal | compact / urgent | 2 / 1 | N7 格式化与紧急调度 |

Pipeline、Sampler、Lifecycle 当前依赖生成的 assembly.rs。其他五个默认配置通过入口、cfg、依赖和 features 接线。Pipeline 的 backends 仅允许映射到各维第二选项。Sampler 和 Edge 的 external 要求 backend 指向提供 Storage 的包，候选实验使用 SDK 的 pool 模板。普通配置验证包存在不能代替实例化编译。

### 资源数据与路径控制

单位 B。ARM 为 Flash / 非栈静态 RAM，IA-32 为 PT_LOAD 文件量 / 内存映像。峰值列来自本轮 ARM RAM 填充值变化的水位，分列内核 / 最大单任务，不等价于联合峰值或栈界证明。IA-32 活动栈未测。

| 默认角色 | ARM | ARM 水位 | IA-32 |
|---|---:|---:|---:|
| Pipeline | 12453 / 88 | 104 / 288 | 11977 / 42833 |
| Monitor | 5906 / 88 | 176 / 280 | 7766 / 38702 |
| Actuator | 5464 / 88 | 104 / 184 | 4627 / 35571 |
| Gateway | 7504 / 120 | 376 / 256 | 6344 / 49604 |
| Lifecycle | 9858 / 280 | 820 / 128 | 15445 / 58861 |
| Sampler | 2875 / 64 | 104 / 96 | 4496 / 35420 |
| Edge | 3672 / 32 | 48 / 416 | 5695 / 36587 |
| Thermal | 4896 / 40 | 96 / 176 | 4215 / 35111 |

[路径实验](../../results/native/n1/paths.csv)取历史 [platforms](../../results/paper/r36/rebuild/regression/platforms/matrix.csv) 和 [model](../../results/paper/r36/rebuild/regression/model/summary.csv) 中可直接匹配的六角色，另构建 12 次，仅测量未启动。初始两项尺寸同时相同 5/12。将源码路径映射至历史 clean0036 前缀，IA-32 每镜像出现 5–9 次该前缀，两项尺寸同时相同提高到 10/12。Gateway 仍有 ARM 文件量 +4，IA-32 文件量和映像均 −4。两组完整 ELF 哈希均为 0/12 一致，剩余差异未归因。N2 必须同路径、同优化、同输入配对，比较加载段和行为，不能直接拿历史绝对值算收益。

### 复现与问题处理

Windows 从仓库根目录运行。该工作树的 .emu、target 下的 node_modules、QEMU、GCC、cc26、ref 通过目录联接共享 contracts 工作树，按只读依赖使用，勿在其中原地安装或清理。另复制 ia32 的 package.json、package-lock.json、seabios.bin、policies.json。其他机器按 inputs.json 提供相同依赖。首次核验因自动 CRLF 转换使 design.sha256 字节变化而停止。三个摘要文件按 Git 原字节核对并恢复，以 .gitattributes 为历史摘要固定 LF，未重算旧摘要。Lifecycle 的保护器生成路径用 <ROOT> 归档。编译存在旧未使用导入、函数与模拟器时钟警告，未改变判定。

先用第一条检查已归档记录。重采集应在单独副本执行，freeze、boot、paths 会覆盖当前副本的 N1 数据。每次构建独立使用临时 Cargo 目录，计时和 ELF 摘要可能漂移。比较差异后才可执行最后一条以生成新清单。

```powershell
python -B tools/native/verify.py
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:CARGO_INCREMENTAL = "0"
$env:CARGO_NET_OFFLINE = "true"
python -B tools/r36/verify36.py
python -B tools/r34/policy34.py
python -B tools/native/freeze.py
python -B tools/native/boot.py
python -B tools/native/paths.py
python -B tools/native/verify.py --live --seal
```

N2 入口为 Pipeline。验收 0x2a 及 ARM 头帧，独立工作区、无 Python、无 ASSEMBLY、无旧 target。冻结本轮程序行为及测量口径，保留旧工具作为实验对照。

## N2　Pipeline 原生构建

以 N1 acffe7b 为对照。[构建指南](../../systems/pipeline/README.md) · [实验报告](N2.md) · [原始记录](../../results/native/n2/) · [验证工具](../../tools/n2/)。

独立 Cargo 包以五个具体构件调用原泛型入口。工作树和仓库外子集在无 Python 命令、无 ASSEMBLY、空构建目录下各编译两端。验证漏掉板级参数的拒绝路径。修复 IA-32 等待中断入口不可见、宿主路径过长与空环境变量覆盖配置。补列 ARM 共享回调依赖的三个应用源码。未改 R36 运行时和 N1 快照。

最终 7 个镜像 42 次启动，UART 符合 N1。ARM Flash 12453 B、非栈静态 RAM 88 B、内核和任务栈水位 104 / 288 B 不变。IA-32 文件量 11977 → 11857 B，路径映射后的 SDK 同为 11857 B，不计入组装收益。早期水位断言及证据限制见报告。N3 在保持现有接口约束的基础上测试 32 个候选、外部队列、事件缺失与任务类型错误，再抽取共用层。不要把试验脚本变成正常构建入口。

## N3　统一入口与绑定

N2 已推送至 research/native-assembly 的 [f979888](https://github.com/le-monde-bleu/tinkertoy-rs/commit/f979888e6cd507c1c1a72ae7fc6e7a897cb9f282)。[N3 报告](N3.md) · [原始记录](../../results/native/n3/) · [安全边界](INVARIANTS.md)

从事件应用和 Pipeline 提取 Assemble，分开处理事件状态构造和作业函数绑定。独立下游 Pair 只需实现 Queue<Job>。ARM 按职责拆开回调，原共享端口保留作对照。修正固定启动地址误判，调整初始化与内联以消除 Monitor 内核水位增长。

两端覆盖全部 74 个 R36 合法项，加上下游、隔离、桥接与 SDK 共 98 份镜像记录。三类预期拒绝命中。原路径 18 组 59 条回归通过，主机 Miri 46 + 1。保持旧回调的两端镜像与 N2 原生哈希相同。ARM Pipeline 去除额外处理后 Flash 减少 1632 B、静态 RAM 减少 80 B，任务水位增加 8 B。Monitor、Actuator 的 ARM 默认 Flash 各增加 18、22 B。下一阶段转向 Lifecycle、队列与栈的资源保护，不能从当前类型可接入性推导行为安全。

## N4　Lifecycle 与资源保护

N3 提交 [149e7a1](https://github.com/le-monde-bleu/tinkertoy-rs/commit/149e7a1782ae485ebfe8e43e4fd877072322940d) 已推送。原生路径迁入 Lifecycle，配方覆盖内存、调度事件与任务属性，静态绑定 CheckedReady 和 CheckedBook。保持旧 SDK 对照。Miri 暴露父入口地址重复取值不一致，统一静态表后重测。本轮 [实验报告](N4.md) · [原始数据](../../results/native/n4/) · [责任边界](INVARIANTS.md)。

每平台 56 个用例、52 种不同配置，覆盖 24 对队列与栈分配器。两个平台共 112 个原生 Lifecycle 镜像、46 个 SDK 对照、76 个既有原生镜像、22 次预期编译拒绝。16 个 ELF 的 96 次受控回收均通过。18 组 59 条历史回归、46 项历史和 8 项新增 Miri 通过。ARM 默认配置相对 SDK full 减少 4 B Flash，静态 RAM 和栈水位不变。相对普通 SDK 的 MSP 水位增加 360 B，不能忽略完整保护的成本。

保留 R34 准入与历史配对证据的区别。N5 再迁移 Sampler 和 Edge 的异步所有权，当前结果不授权省略任何保护。

## N5　异步资源契约与闭环

N4 [e01e6ff](https://github.com/le-monde-bleu/tinkertoy-rs/commit/e01e6ff60c3a042ec757175ab5ac9e2bc78ecffa) 已推送。两套原生系统复用 Assemble，Sampler 使用原 Endpoint，Edge 使用原 Lane 和 Channel。Rust 类型约束匹配协议与对端，保留各运行时检查。另为单请求设备提供 RequestDomain 组装库，避免将单请求模型强加到共享串行端点。

[实验报告](N5.md) · [归档](../../results/native/n5/) · [安全边界](INVARIANTS.md)。N1 的 128 个双端候选中，112 个合法原生镜像与 112 个旧 SDK full 镜像逐条比对业务响应，16 个不合法候选及 14 个额外声明负例按预期拒绝。Q/T/E 强对照均通过。历史编译及测量存在共享文件依赖，修正运行顺序后 18 组 59 条命令通过。重建复核 N3、N4 共 188 个原生镜像。Miri 通过 46 项历史测试和 7 项新增测试，包含 R32 E1–E8。归档离线复核通过。

全部同配置 ARM 对照的 Flash、静态 RAM、MSP 和任务栈水位相同。IA-32 各对的 .text、.data、.bss 大小相同，.rodata 主要受源码路径影响。以上结果限定于同保护集合。N6 再核验契约决策和证据失效，不将对端声明当作实际停写。

## N6　契约自动选择、手写配置与证据失效

[实验报告](N6.md) · [判定表](../../results/native/n6/decisions.csv) · [失效矩阵](../../results/native/n6/invalidations.csv) · [安全台账](INVARIANTS.md)

N5 以 6af7bf3 推送并冻结。原生包保留原默认保护，新增三个 checked 入口。Rust 宿主包执行来源校验、规则判定、手写审查及验证范围计算。先以八个独立 full 启动建立配对观测，再核验裁剪。N1 和 R35 默认手写集合不同，补跑两个 both 镜像。N6 主矩阵 174 次启动、24 次预期拒绝，另有 16 次诊断拒绝。582 项义务逐项相符，理由中更新了证据批次。判定错误和漏边故障分别验证。

18 组 59 条历史命令、300 个既有原生镜像、61 项 Miri 通过。解决了 Miri sysroot 与宿主 vendor 依赖源冲突、ARM 必须在模拟器退出后读取 RAM 快照以及 Cargo 未知 feature 诊断匹配问题。默认 ARM Lifecycle 从 full 到 auto 减少 588 B Flash、104 B 静态 RAM 和 360 B MSP。六类替换的主机单元执行从 144 次降至 68 次，与精确手写相同。自动化依赖正确的图和可信回执，未测人时。N7 继续八角色与外部开发者验收。

## N7　八角色覆盖与外部工程

[报告](N7.md) · [候选表](../../results/native/n7/coverage.csv) · [验收记录](../../results/native/n7/) · [开发者入口](DEVELOPER.md)

N6 已以 4924418 推送。Gateway 两种格式化、Thermal 紧急调度均已在 ARM 与 IA-32 由 Cargo 原生组装，补齐 N1 范围内八角色入口。238 行中 222 项有运行记录、16 项非法，前六个角色复用 N3–N6 数据。当前新跑 6 个 SDK、6 个原生、14 个外部镜像。10 次不支持的构建、2 个 Rust 反例均拒绝，主机和 Miri 各 7 项通过。无需修改 N6 来源清单。

仓库外 Meter 在 SingleFlight 和两样本窗口替换队列，再切换池。Alarm 保留 Thermal 应用、替换为 FIFO，实测高温时输出顺序变化。检查路径改为分类错误与端口停机后，Meter 双替换 full 相对普通模式增加 56 B ARM Flash，112 B IA-32 文件量。接入成本及变体见报告。没有独立人员参与。保留普通、局部完整检查、请求裁剪三类结果；N8 仍负责全新环境和最终交付复核。

## N8　独立重建与最终验收

[N7 已推送 aabe95b](https://github.com/le-monde-bleu/tinkertoy-rs/commit/aabe95b8c3c3ef2275eac5959347cd41fd4def3c) · [报告和复现步骤](N8.md) · [数据](../../results/native/n8/) · [只读复核](../../tools/n8/verify.py)

在 R36 与 N7 的独立检出上分别重建。另从 N7 提取不含 Python 的源码，Linux 断网构建、Windows 按 SHA-256 接收。两平台 16 个默认镜像和 28 个变体验证通过，另有两次热构建。历史 59 条命令、46 项 Miri 与新增 22 项 Miri 分列。N3–N7 重新执行组合、非法接入、增量失效和下游实验。N3 重链接摘要与旧值分列，未覆盖旧授权。修正 Pipeline 活动栈检查条件。Gateway 和 Thermal 跟踪超时的处理及旧 N5 清单版本要求见报告。

Edge 的 ARM Flash、静态 RAM 和联合峰值持平。Monitor 和 Actuator 的 Flash 增加 18 和 22 B。自动复核与精确手写各执行 68 次，checked 冷构建变慢。IA-32 记录到正的宿主中位配对差。保留这三项限制，不承诺普遍性能或开发成本收益。后续组装以系统包 Cargo 入口为准。
