# P10　第一阶段功能基线 A

[工程方案](../../docs/type-safe-composition/P1-P20.md) · [追踪](../../docs/type-safe-composition/TRACKING.md) · [不变量](../../docs/type-safe-composition/INVARIANTS.md) · [逐项覆盖](../../docs/type-safe-composition/coverage.csv)

## 结论和边界

P9.6 为 `8a8ac4fe`，N30 为 `b8a2b0b8`。A 的生产输入以 [59 个文件的 LF 哈希](results/inputs.json) 为准。空 target 从 Git 提取当前九包工作区，包含清单、锁、两端配置和测试，不带旧内核、历史应用和 Python 组装器。首次发现体积回归后仅改 [Events](../../modules/src/execution.rs)，换空 target 重建，逐文件核对干净副本与归档。旧目录留作历史证据，不进入生产依赖图。外部工程以路径依赖读取公共包，构建只用 Cargo、rustc、链接器和仓库内的 Rust 链接脚本。主机自动化、测量及 N30/C++ 对照另需下述工具。

- [宿主](results/host.txt) 与 [Miri](results/miri.txt) 各 33 项，核对同名测试。Miri 不能执行目标切换汇编。P4、P5、P6 各拒绝 3、5、3 例，P7 含 P3 的两组各 4 例，P8 拒绝 4 例。P9.6 的 ARM 19、IA-32 4 个拒编结果含跨阶段复用，另有 5、2 个成功对照，不能相加当作不同性质数。
- QEMU LM3S811 和 v86 各 9 条当前系统回执，含普通启动、寄存器探针、双任务通知、时钟、九线程、嵌套事件和三应用。另跑 N30 六条、修正 C++ 三条、下游各十条，共 47 条，排除重试和测量重放。[业务审计](results/uart.json) 中 Monitor、Actuator、Gateway 输入 3/21/9 帧，输出 40/88/486 B。只归一化前两者问候中的地址，保留分片与原始字节。每一角色五份结果相同。
- [C++ 重建](results/cpp-build.json) 用 GCC 11.3.1、-Os、动态分配及简单 panic。作者原样与修正各三份 ELF 全部匹配历史 SHA-256。编译保留上游 volatile、APSR 和 CoAP 返回路径等警告。原样只列静态尺寸，运行使用 UART 覆盖，Actuator 另加空闲恢复修正。未修改作者源树。IA-32 缺同配置 C++ 应用镜像，未给出其开销和活动栈。

## 规模与复杂度

[清单、原始计数和镜像](results/report.json) 中 counts 按路径计数，排除测试目录，当前 Rust 文件截到行内测试模块之前。通用口径 code 去空行和 C 风格注释，decisions 计 if、match/switch、循环及短路词法出现次数，不能等同圈复杂度。C++ 排除 CMSIS、Dependencies 和 playground，含通用库、运行时和两架构。节点间重复文件逐路径计入。N30 原始输入含内联测试，故另列沿用 P1 的可比口径。

|范围|文件|code|decisions|
|---|---:|---:|---:|
|原版六个通用目录|92|10791|1067|
|原版三个 Kernel 的 Sources|46|2301|55|
|N30 框架原始文件|64|8436|808|
|A 的 foundation、modules、composition|20|2809|259|
|其中机器底座含汇编|8|951|83|
|A 三系统接线|5|454|53|
|A 三应用与共享协议|4|185|18|

按 P1 的 scope.metrics，N30 → A 为 8370 → 2809 行，函数 789 → 266，if/match 452 → 139，while/loop 38 → 17，短路 254 → 86，cfg 75 → 15，公开 trait 63 → 32，公开结构、枚举、联合和别名 176 → 67，宏 21 → 5。N30 扣除六份 host 文件仍有 7813 行。A 核心只有 composition → modules 一条包依赖，底座零上层依赖。全量工作区见 [Cargo 图](results/p2.json)。A 未包含 N30 的八应用和第二阶段资源契约，差额不能全部解释成语言收益。沿 P9.6 只统计框架 Rust 源码为 2614 → 2618 行，宽口径分支代理 320 → 322，含汇编 2805 → 2809 行。实验工具、夹具及文档均不计入。

## 资源结果

以下顺序固定为 Monitor、Actuator、Gateway，单位 B。ARM Flash 为 SHF_ALLOC 有文件内容节之和，含初始化数据，不计节间空洞。RAM 按 SRAM 地址范围计节，扣除 .stacks，不能把 ELF 可写标志当作 SRAM 地址。Rust 另留 2048 B MSP 和 1040/1040/4160 B 栈池，含每槽 16 B 间隔。C++ 每个内核栈 1024 B，池中每个任务另占 1024 B 和 16 B 头，链接器符号划区不在静态节里，不将剩余可分配区计作已用。IA-32 按 PT_LOAD 文件量和内存量分别求和，内存量已包含代码。

|实现|ARM Flash|ARM 非栈静态 RAM|IA-32 文件量|IA-32 内存量|
|---|---|---|---|---|
|C++ 原样|3269 / 3056 / 4272|216 / 213 / 268|缺测|缺测|
|C++ 修正|3265 / 3056 / 4264|228 / 225 / 268|缺测|缺测|
|N30|2884 / 2736 / 6108|104 / 96 / 240|5489 / 5224 / 8582|28245 / 27964 / 43750|
|P9.6 同环境初测|3312 / 3306 / 5976|88 / 72 / 272|8522 / 8605 / 8221|31262 / 31329 / 43429|
|A|2428 / 2412 / 5976|88 / 72 / 272|4242 / 4213 / 8221|26974 / 26929 / 43429|

IA-32 的 N30 历史 5733/5472/8794 与本轮重建有差异，未单独确认漂移原因，当前节和与段和分开保留，以本轮同工具重建为准。A 比 N30 两端文件量都小，但 Gateway 比修正 C++ 多 1712 B Flash。A 的 Readers 使用通用 Multi、索引链、等待 FIFO 与逐读者进度，N30 使用 Workers。机器 STATE 236 → 268 B，解释 RAM 的 +32 B，不把全部变化归于某个字段。ARM A 的三镜像合并预留与静态节后为 3176/3160/6480 B。

[初测](results/initial-report.json)和[最终反汇编摘要](results/disassembly.json)定位到事件队列的两个重叠搬移。ARM 的 memmove 函数为 836 B，IA-32 的两个格式化函数为 2162 和 749 B。入队先检查满，再由高向低移动，出队先确认接续处理器存在，再由低向高移动。保留顺序、错误回滚及边界检查。改动后两端 copy_within 或 memmove 专用符号消失，ARM 两应用各省 884/894 B，IA-32 各省 4280/4392 B。总差额含内联和布局，不能直接累加符号。Gateway SHA 不变。

|ARM 实现|内核写水位含启动|任务写水位，主任务及其余每槽|首任务后内核峰值|任务独立峰值之和|联合活动峰值|
|---|---|---|---|---|---|
|修正 C++|84 / 84 / 88|320 / 216 / 128+3×356|84 / 84 / 84|320 / 216 / 1208|404 / 300 / 1012|
|N30|64 / 88 / 112|320 / 240 / 104+3×272|40 / 88 / 112|320 / 240 / 920|360 / 304 / 1032|
|A|64 / 56 / 400|320 / 240 / 112+3×264|64 / 40 / 160|320 / 240 / 904|360 / 280 / 1040|

共享插件与 P1 哈希不符，使用 experiments/tools/trace_sp.rs 当场编译，记录源、DLL 和镜像哈希。从异常保存点和 SP 变化重放，保留挂起任务，补入软件保存的 32 B，联合峰值取同一时刻。0xA5 写水位、SP 预留和峰值之和含义不同。Gateway 启动在底座初始化状态写入时触及 memcpy，PC 0x1284，MSP 400 B，运行后内核最多 160 B。保留按值初始化，避免为降低一次性峰值在底座增加分字段裸指针写入。联合活动比 N30 多 8 B。Monitor 的内核峰值也增加 24 B，联合值持平。轨迹是给定输入下的观测，不是最坏栈上界或写前保护。

## 仓库外开发与十类 Module 验收

[应用](app.rs) 固定输入 35、85，预期先处理普通采样再选择告警。[第一组](air.rs) 在单个工作线程中调度两个逻辑作业，选择结果不作为机器槽位。整换调度器只切一个特性，扫描实现复用 P5 下游文件，客户端、框架零改动。第二组 [服务与任务表](routes.rs) 保留采样客户端，先注入未知服务，再切换路由、钩子或记录。两组间的功能不同，仅组内逐项比较。

|变体|ARM Flash|IA-32 文件量|两端 STATE|
|---|---:|---:|---:|
|queue / basic 无时间片预算 / scan|4628 / 4604 / 4556|5887 / 5855 / 6464|112 / 108 / 12|
|local 替换告警例程|4628|5887|112|
|pool / buddy 有界账本|4936 / 5156|6387 / 6723|120 / 124|
|direct / table|1381 / 1381|2730 / 2730|24 / 24|
|hooks / compact|1516 / 1369|2907 / 2762|28 / 12|

[定点扰动](results/prune.json) 在临时副本逐次仅向一个实现插入 black_box，比较同路径完整 ELF。两端各五组均为选中变、未选不变。结合 [ELF 节与 STATE](results/report.json)、[反汇编及装载内容指纹](results/disassembly.json) 和真实串口检查。每项结论仅及被检查的配方与操作。

|Module|判据与结果|
|---|---|
|01 Constraints|P4/P5 多种表示与缺能力、事件、P9.6 编译对照通过。纯类型条件不引入注册表。|
|02 Scheduler|队列与扫描同一客户端及就绪余项通过。P5 创建策略和存储替换。Linked.push 只影响队列。basic 的 Budget 为 ()，STATE 少 4 B，ARM 对齐后静态节零节省，扫描在 IA-32 反增 577 B。|
|03 Memory Allocator|P6 独立区间分配器和内置组合、对齐器与账本替换，耗尽、重复归还和所有权拒绝通过。外部试用 8 B 申请及归还，固定池与 Buddy 的 take 互不影响，静态版无账本字段。无全局堆和自行管理有界区间分开。|
|04 Context Switcher|两端配套更换，寄存器、嵌套返回、失败槽和抢占通过。非嵌套深度为零，父帧数组零长，保留共享异常入口。|
|05 Execution State|后端与帧配套，实机路径由模拟器执行，P2/P7 检查返回和参数。每个目标仅编译对应后端，帧槽与任务数同源。宿主探针无机器恢复能力。|
|06 System Call|P7 两调用实现和单个 WAIT 封装，非法参数及保留号拒绝。下游配方只连 32，33 被拒，保留公用调用入口。|
|07 Dispatcher|P7 同一业务替换映射及前后动作。单项静态表用命名常量获得静态借用。direct/table 两端加载内容完全相同，独立钩子只在 hooks 存在，状态多 4 B。|
|08 Kernel Service Routines|P7 通知服务整组及单换，P10 本地告警替换通过。接收使能仅影响 Actuator 对照，定时器使能仅影响 Monitor 对照，发送和故障诊断共用。|
|09 Execution Models|P8 同业务 3300、事件在途更新和阻塞拒绝通过。事件/九线程栈池 ARM 2064/5136，IA-32 2048/4992 B。P9 核对事件、线程工作入口和 HTTP 标记。所需入口与栈配套更换。|
|10 Task Control Block|P4 三记录创建、转换、销毁和回滚。含栈完整记录 16 → 12 B，四槽控制器仍为 64 B。下游只存属性，两槽 STATE 24 → 12 B，IA-32 文件量反增 32 B。|

检查包括零堆依赖的包图、源路径、分配符号和最终代码，限当前 Rust 生产配方。无符号本身不能证实任意路径已删除。未穷举所有实现、所有故障或任意第三方行为。S1–S3 留待第二阶段。

## 复核方法

在仓库根运行 `python -B experiments/p10/verify.py`，无需模拟器。它检查冻结输入、回执、镜像绑定和 11 份压缩 SP 记录，含优化前两份。只有建立新基线时使用 --freeze。完整测量在 Windows、Rust 1.82.0、nightly-2025-02-01 Miri、Node 26.13.1、Python 3.12 和 pyelftools 下完成。工具按 P1 的目录布局，N30 同级工作树固定在 b8a2b0b8，模拟器依赖在其 target 下，C++ 的 target/ref 与 xPack 工具链在同级 tinkertoy-rs。设 C、F、R 分别为干净仓库、仓库外两个全新目录，D 为 N30 target 绝对路径。

1. 在 C 用空 target 及 CARGO_INCREMENTAL=0，创建 out。运行 `cargo test --workspace --lib --tests --frozen` 及 `cargo +nightly-2025-02-01 miri test --workspace --lib --tests --frozen`。在 experiments 下依次运行 p4/check.py、p5/check.py、p6/check.py、p7/external.py 和 p96/check.py，保留 Git 历史供旧版拒编对照。
2. 在 C 依次执行 `node experiments/p{2,7,8,9}/check.mjs D` 的四个脚本，标准输出保存为 out/p各编号.json。运行 p8/audit.py 时将输入路径 experiments/p8/results.json 指向 out/p8.json，接着执行 `python experiments/p9/audit.py out/p9.json`。两目标分别用 `cargo build --frozen --release --target TARGET --bins` 加 `-p tt-smoke --features probe` 及 `-p tt-irrigation --features boot`。运行 p95/measure.py 保存 out/after.json，p95/audit.py 参数为 out 和 experiments/p96。
3. 在 C 执行 `node experiments/p10/field.mjs D F` 及 `node experiments/p10/field.mjs D R routes`，分别输出到 out/field.json、out/routes.json。脚本只复制夹具和写路径，生成后可在仓库外直接 cargo build --release --frozen --bin field --features boot --target TARGET。
4. 从原工作树按顺序运行 experiments/p10 下的 Python 脚本 `cpp.py C`、`trace.py C`、`prune.py C F`、`report.py C F R`、`inspect_elf.py C F R ARM_OBJDUMP`。C、F、R 用绝对路径。初测对照可另将 P9.6 的同配置 target 保留为 C/target-initial。保存 out 下的 JSON 和文本，原始轨迹压缩为 gz。编译器和时间戳会影响部分工具哈希，动态指令数受模拟器时序影响。
