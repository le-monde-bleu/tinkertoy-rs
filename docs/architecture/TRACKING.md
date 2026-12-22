# 构件化架构重构追踪

## 2026-12-22 · P1 工程结构

[分阶段计划](PLAN.md) · [根包](../../src/lib.rs) · [构件依赖验收](../../tools/p1_workspace.py) · [实验归档](../../results/architecture-p1/environment.json)

基线为 main 的 ad77ef9d2fe47e25de93db5ba83b12c7c1a23e56。工作树为 tinkertoy-rs-architecture，分支为 refactor/component-architecture。独立于 research/route-a。P1 要验证的是通用库可以单独编译、被外部工程直接选择，同时原有应用和实验仍能运行。

### 代码边界

| 包 | 职责 | 直接依赖（省略 tt-） |
|---|---|---|
| tt-foundation | BitVector | 无 |
| tt-interfaces | Id、Priority、State | 无 |
| tt-scheduler | 内核调度状态、策略和调度组装 | interfaces |
| tt-memory | 内存算法、堆和覆盖存储 | foundation |
| tt-task | 任务、控制器和属性 | interfaces、memory、scheduler |
| tt-execution | 运行时执行机制 | interfaces、scheduler、task |
| tt-event | 事件注册与派发 | interfaces |
| tt-services | 格式化与通信协议 | 无 |
| tinkertoy-rs | 旧模块路径重导出、特性转发、原有主机示例支持 | 六个功能库 |

每个库保留 no_std 和 forbid(unsafe_code)。构件以功能和状态所有权划分，同一库内可以保留多个替换策略。共享类型只有一个定义，避免用同名结构体在库之间转换。任务属性相关实现随任务库维护，满足 Rust 的孤儿规则。Fresh 的消耗操作跨包可用，构造仍受限，非法构造触发 E0423。库级禁用 unsafe 不覆盖平台入口及汇编，亦不能证明跨构件协议正确。

旧入口经根包访问六个功能库。外部样例由测试临时创建，只声明 memory、scheduler 和 task 三个直接依赖。P1 保留 examples/board 与 ia32 的业务、设备和装配逻辑。P2 提取平台，P3 提取应用，P4 建立独立系统工程。尚未验证所有系统均可脱离根包。

### 问题与处理

- 旧探针用 rustc 直接编译 src/lib.rs，无法解析跨包依赖。改为由 [workspace.py](../../tools/workspace.py) 从本次 Cargo 编译的 JSON 消息获取准确的 rlib，并传入依赖搜索目录。静态和 alloc 版本按参数区分。工作区排除 target，防止归档基线被当前工作区接管。
- 旧 smoke 测试并发覆盖同名镜像，启动时还存在固定延时。改为每次创建临时目录，Rust Gateway 通过 QMP 确认进入等待状态再发送请求。修复后重复三对并发运行均通过。
- R9 和 SysTick 对照工具依赖单包布局。历史构建绑定对应提交及当时的 IA-32 驱动，避免把 P1 文件混入历史对照。现版依赖验收单独运行。旧归档保留，历史测试的回放不计作 P1 新测。
- 跨包路径进入 IA-32 只读段。保留原始构建结果，另做路径控制实验，见后文。

### 回归记录

| 项目 | 结果 |
|---|---|
| 工作区 | fmt、Clippy、默认、alloc、全特性测试通过。9 个包依赖检查、8 个库在两目标共 16 次独立检查通过。下游工程在主机、Cortex-M3、i686 编译通过 |
| 对照与错误路径 | 原版 C++ 调度对照 24 组、行为探针 24 项、2/4 任务 FIFO、生命周期和内存对照通过。8 组有效配置编译成功，对应反例均按预期拒绝 |
| 通信与应用 | 两种格式化路径各 532480 个输入，均接受 41333 个、拒绝 491147 个。干湿边界、阀门、缺水、补水、ACK、分片、突发和非法报文通过 |
| Cortex-M3 | QEMU 默认三应用、格式化、栈实验构建、六种生命周期配置、原版对照和扩展测试通过 |
| IA-32 | v86 启动、陷入返回、定时器、串口、三应用、回滚、抢占、阻塞唤醒、动态与保留策略通过 |
| 安全边界 | 旧基线与 P1 按审计脚本均为 58 行 unsafe 标记、63 个块、103 行覆盖。统计范围见 [审计脚本](../../tools/unsafe_audit.py)，不等于安全证明 |
| 扩展移植 | FreeRTOS 和 Zephyr 重新构建三个应用。与 IA-32 分别跑边界、分片、突发、二进制载荷、控制器联动和 1000 次 Gateway 请求。用摘要哈希核对 IA-32 三应用和路径控制组使用相同镜像 |
| 历史回放 | acceptance/verify、verify_ports、verify_archive 两套归档、ia32_metrics 均通过 |

[日志摘录](../../results/architecture-p1/acceptance/checks.txt) · [行为对照](../../results/architecture-p1/audit/cases.csv) · [词法统计](../../results/architecture-p1/audit/modules.csv) · [FIFO 对照](../../results/architecture-p1/acceptance/matched/metrics.json) · [应用负载](../../results/architecture-p1/acceptance/accept-apps/workload.json) · [移植结果](../../results/architecture-p1/acceptance/ports/summary.json)

### 资源结果

[73 项配对指标](../../results/architecture-p1/delta.csv) · [镜像及快照校验](../../results/architecture-p1/images.json) · [IA-32 分段](../../results/architecture-p1/ia32-sections.csv)

Cortex-M3 共 13 组镜像，59 项数值一致。以下列出常规负载，数值为两版共同结果，单位 B。Flash 计入初始化数据，静态 RAM 排除 .stacks。MSP、PSP 是基于填充值的栈水位，PSP 取各用户栈最大值。stack-exp 组只比较静态布局。

| 镜像 | Flash | 静态 RAM | 预留栈 | MSP | 最大 PSP |
|---|---:|---:|---:|---:|---:|
| Monitor | 5697 | 72 | 1040 | 168 | 280 |
| Actuator | 4999 | 72 | 1040 | 104 | 184 |
| Gateway | 7376 | 120 | 4160 | 320 | 256 |
| Gateway fmt-http | 10548 | 120 | 4160 | 320 | 432 |

IA-32 取各 PT_LOAD 的 p_filesz、p_memsz 之和，分别表示文件中装载段大小与装载后占用，单位 B。下表采用路径控制组。装载后占用包括代码、零填充和对齐，不能直接等同 Cortex-M3 静态 RAM。

| 镜像 | 文件段 main → P1 | 差值 | 装载后 main → P1 | 差值 |
|---|---:|---:|---:|---:|
| kernel | 11890 → 11898 | +8 | 38722 → 38722 | 0 |
| Monitor | 10766 → 10766 | 0 | 41694 → 41694 | 0 |
| Actuator | 10130 → 10130 | 0 | 41058 → 41058 | 0 |
| Gateway | 9434 → 9446 | +12 | 52690 → 52702 | +12 |
| lifecycle | 14610 → 14618 | +8 | 58010 → 58010 | 0 |
| dynamic | 32586 → 32558 | −28 | 76932 → 76912 | −20 |
| retained | 32714 → 32734 | +20 | 77060 → 77088 | +28 |

首次直接编译的 [原始指标](../../results/architecture-p1/original.csv) 和 [原始分段](../../results/architecture-p1/ia32-original-sections.csv) 显示 Gateway 的 .rodata 增加 144 B。检查字符串发现 panic 源位置包含绝对目录及跨包相对路径。两个工作树目录长度不同。两侧均通过 [路径映射](../../tools/image_paths.py) 将源码路径映射至稳定前缀，保留包名以便诊断。基线仅在导出副本的驱动中加入相同选项，内核源码未改。两侧均重跑 v86。控制后 Gateway 只读段增加 12 B，代码段不变。dynamic 代码段减少 64 B、只读段增加 36 B。其余配置代码段不变。静态体积的差异不能推断执行时间。原始组保留 CSV，镜像归档以路径控制组为准。

本轮使用模拟器和主机工具，未测实板功耗、硬件时延，未重新采集逐指令活动栈轨迹。历史活动栈结果不作为 P1 水位数据。汇总数据覆盖选定配置，不能外推所有构件组合。

### 复核与重建

仓库根目录运行。先用 python tools/p1.py check 离线从归档重算表格并核对哈希、策略输出和负载次数。需要仓库已有的 ELF 解析依赖。复建应使用独立检出，按 [项目说明](../../README.md) 准备工具链、原版源码、模拟器、v86 和 RTOS 依赖。baseline 会拒绝覆盖已有 target/p1-base。capture 和带 --write 的命令会更新对应实验文件。

~~~powershell
cargo fmt --all --check
cargo clippy --workspace --all-targets --all-features --offline --locked -- -D warnings
cargo test --workspace --offline --locked
cargo test --workspace --offline --locked --features alloc
cargo test --workspace --offline --locked --all-features
python tools/p1_workspace.py
python tools/p1.py baseline
python tools/reproduce.py --offline --corrected
python tools/cpp.py --uart
python tools/cpp.py --demo
python tools/acceptance/applications.py
python tools/build.py --stack-exp
python tools/build.py --probes
python tools/ia32.py
python tools/parity.py --built
python tools/assembly/run.py
python tools/round12/compare.py
python tools/acceptance/run.py
python tools/checks/negative.py
python tools/checks/wire.py
python tools/unsafe_audit.py
python tools/audit/run.py --host
python tools/rtos_build.py
python tools/ports.py
python tools/round12/arm.py --write --p1
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/p1.py capture
python tools/p1.py check
python tools/acceptance/verify.py
python tools/verify_ports.py
python tools/verify_archive.py
python tools/verify_archive.py 2026-12-18-ia32
python tools/ia32_metrics.py
~~~

本次单独完成构建后用 reproduce.py --offline --corrected --built 重跑功能回归。要重做路径因素实验，在临时检出中进入 target/p1-base 运行 python tools/ia32.py，返回根目录运行 python tools/ia32.py --original-paths，再执行 capture。恢复路径控制组用 python tools/p1.py baseline-pc 和 python tools/ia32.py 后重新 capture。acceptance 子目录为当次各独立工具输出摘录，不由 capture 覆盖。
