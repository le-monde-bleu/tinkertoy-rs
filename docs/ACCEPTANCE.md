# 最终验收 · 2026-12-18

验收基线为已推送的[第十二轮 d9edf1c](https://github.com/le-monde-bleu/tinkertoy-rs/commit/d9edf1c1b6461749815ab4b9f3a3bfa58e48c2c0)。本次不改 Rust 内核和上游仓库。验收范围是公开组件的代表性配置、三个应用以及已支持的模拟平台。按此范围可结束核心机制复现。未修改原版的 UART 稳定性单列为失败项。不能把通过的观察点数换算成复现百分比。

本页记录最终验收时的状态。后续已补齐 [IA-32 动态策略](PORTS.md)，验收时的模块行数和镜像数据保留原值。

## 1. 逐模块核对

以[固定版本](../tools/reference.py)和[文件清单](../results/2026-12-18-round12/files.csv)为依据。本轮重新生成并比对清单、边界观察和装配矩阵。表中“直接对照”表示运行了两端相同输入，“独立验证”表示只验证了 Rust 的契约或平台行为。

| 原版模块 | 本轮核对的 Rust 实现和结果 | 等价边界 |
|---|---|---|
| Scheduler 装配与约束 | [类型装配器](../components/scheduler/src/scheduler/assembly.rs)可分别绑定十类事件。[24 组配置](../results/2026-12-18-round12/matrix.csv)直接对照 288 个选择点和 96 个时间片余额，一致。两端各一组合法配置通过，分别拒绝 2、8 组非法配置 | 代表性组合，未穷举模板。保留动态事件入口 |
| 调度策略与扩展 | [Multi](../components/scheduler/src/scheduler.rs)支持 FIFO、优先级、静态多级、按需工厂、稀疏映射和委托。直接对照保留空层时的出队、创建与销毁。ARM 独立验证非空队列换策略和空层回收 | 索引、Rust 容器与 C++ 侵入链表或 STL 实现不同。未修改的 Normal::StlMapImp 有实例化错误，动态直接对照使用 Virtual 版本 |
| 调度事件 | [边界观察](../results/2026-12-18-round12/cases.csv)覆盖同级抢占、批量唤醒、时间片重装等。[调度测试](../tests/scheduling.rs)和[兼容测试](../tests/compat.rs)覆盖排序、委托及批量处理 | 批处理用切片，非法输入返回错误。24 项边界观察跨多个模块 |
| Execution 任务与属性 | [任务](../components/task/src/task.rs)、[属性](../components/task/src/attributes.rs)、[控制器](../components/task/src/controller.rs)支持共享、专用、可回收栈以及初始化、优先级调整、阻塞、退出和复用。五种 ARM 控制块布局一致，六轮父子任务选择和属性值一致 | C++ 探针手动更新状态。Rust 自动同步、失败回滚及析构独立验证。控制器最多 256 槽 |
| 调度分派、事件和线程 | [运行时](../components/execution/src/runtime.rs)、[事件](../components/event/src/events.rs)、[内核](../components/scheduler/src/kernel.rs)与板级注入器覆盖抢占、协作、嵌套、挂起、接收及唤醒。六种生命周期镜像各跑六轮 | ARM SVC 外层最多三个参数。保留输入检查，未逐项复制用户跳板和致命错误约定 |
| MemoryAllocator | [分配器](../components/memory/src/memory.rs)、[堆](../components/memory/src/heap.rs)、[块内链表](../components/memory/src/overlay.rs)覆盖对齐、位图、固定池、空闲链表、分裂及合并。Buddy 的 1340 条命令与修正副本一致 | [未修改原版](../results/2026-12-18-round12/paired.json)在 256 B 池分配 128、128、64 B 时返回重叠地址。修正仅在临时头文件中。板级动态堆单独验证，1024 B、20 个记录槽，Box 分配失败仍可能终止 |
| TinkerLibrary、Print 和运行库 | [打印](../components/services/src/print.rs)与原版 Print.c 的四对 ARM 输出一致，验证有界写入、回调、转储。core、alloc 和借用类型承接基础容器及字节操作 | 4096 字节限制，未实现完整 C 可变参数 ABI、通用 C++ 运行库及全部调试宏 |
| Architecture、Runtime 与板级服务 | [ARM 板级实现](../examples/board/mod.rs)验证启动、向量重定位、SVC、上下文切换和 PL011。[IA-32](../ia32/kernel.rs)验证保护模式、PIT、IRQ4、用户态与切换 | QEMU 和 v86 限定。动态堆及动态策略只在 ARM 裸机和主机验证。无真机和 FastModel 周期结论 |
| 应用和控制端 | [协议](../components/services/src/wire.rs)、[传感器](../src/monitor.rs)及三个示例通过阈值、缺水、补水、确认、分片、突发及二进制负载测试。[移植摘要](../results/2026-12-18-acceptance/ports/summary.json)覆盖 IA-32、FreeRTOS、Zephyr 各三套应用 | 串口稳定对照使用修正副本。控制端复现协议和自动化场景，未追求作者界面一致 |

## 2. 同配置调度器实验

[驱动](../tools/acceptance/driver.c)与[链接脚本](../tools/acceptance/pair.ld)共用。QEMU LM3S811EVB，Cortex-M3，8 KiB SRAM，2 KiB MSP。两端均为固定容量、单级协作 FIFO、无时间片、无优先级、无堆。以 0 号任务起步，创建其余任务后循环执行让出、阻塞、让出、唤醒，最后逐个终止。[测试程序](../tools/acceptance/run.py)按独立队列模型逐字节核对。每种配置三次冷启动，2 任务每次 28 步，4 任务每次 56 步，共 504 个返回值一致。

| 任务数 | 实现 | Flash（B） | 静态 RAM（B） | MSP 水位（B） |
|---:|---|---:|---:|---:|
| 2 | C++ | 300 | 32 | 24 |
| 2 | Rust | 656 | 44 | 112 |
| 4 | C++ | 480 | 48 | 36 |
| 4 | Rust | 704 | 60 | 144 |

[原始数据](../results/2026-12-18-acceptance/matched/metrics.json)含 ELF 哈希和每次水位。三次读数相同。C++ 使用作者 LinkedListImp 和事件处理器，任务链接及当前指针常驻。Rust 使用裁剪后的 Multi 和 Fifo，仍维护槽位状态及错误检查。两端增加两个任务都多用 16 B，Rust 在这两个测点均多出 12 B。测量含共同驱动、初始化和测试适配代码，不含任务栈或真实切换。GCC -Os 与 rustc opt-level=s、LTO 的结果不能归因于语言本身。

## 3. 同工作负载的应用开销

[应用测试](../tools/acceptance/applications.py)对两端都使用每栈 1024 B 加 16 B 头，Monitor 和 Actuator 各一个共享栈，Gateway 一个空闲栈和三个工作栈。C++ 默认 MSP 预算 1024 B。Rust 默认预留 2048 B，另用 1024 B 链接约束重新构建，三个 ELF 与默认版逐字节一致。核对完整区和顶部 1024 B 的水位相同。链接约束只限制静态布局，不提供硬件越界保护。

C++ Monitor、Gateway 用 UART 修正副本，Actuator 还修正空闲任务恢复。双方无填充、无重试，Monitor 三次逐字节输入，Actuator 32 轮分片开关，Gateway 1000 次一问一答。[负载记录](../results/2026-12-18-acceptance/accept-apps/workload.json)与[镜像和快照指标](../results/2026-12-18-acceptance/accept-apps/apps.json)分别保存。

| 应用 | 实现 | Flash（B） | 静态 RAM（B） | MSP 水位（B） | 各用户栈水位（B） |
|---|---|---:|---:|---:|---|
| Monitor | C++ 修正 | 3265 | 228 | 84 | 320 |
| Monitor | Rust | 6239 | 72 | 232 | 280 |
| Actuator | C++ 修正 | 3056 | 225 | 84 | 216 |
| Actuator | Rust | 5551 | 72 | 120 | 184 |
| Gateway | C++ 修正 | 4264 | 268 | 88 | 128 / 356 / 356 / 356 |
| Gateway | Rust | 8256 | 120 | 320 | 72 / 256 / 256 / 256 |

Flash 按已分配的闪存节加初始化 data 计。静态 RAM 统计 RAM 节，不含另列的栈池和 MSP，未计段间空洞。Rust 分别节省 156、153、148 B 静态 RAM，Flash 增加 2974、2495、3992 B。若保留 Rust 默认额外的 1024 B MSP 预算，静态 RAM 的节省不足以抵消这部分预留。向量表位置、驱动、运行库和编译器不同，整机差额不能解释为调度器差额。

## 4. 执行跟踪与独立回归

与执行跟踪的哈希对应，未修改 C++ 的 Monitor、Actuator、Gateway 镜像分别占 Flash / 静态 RAM 3269 / 216、3056 / 213、4272 / 268 B。Rust 三镜像与上表相同。对照使用相同应用和任务模型，但未修改原版无法稳定完成上表的分片负载。

上表是 0xA5 填充水位，含启动。下表用[第六轮方法](ACTIVE_STACK.md)重采 36 条跟踪，C++ 使用未修改的原版，统计执行期间内核峰值加各用户栈独立峰值。该和可能超过同一时刻的占用。每项三次成功启动，原版 Actuator 另有一次超时。失败尝试不计入成功样本。

| 合计（B） | 原版 C++ | Rust | FreeRTOS | Zephyr |
|---|---:|---:|---:|---:|
| Monitor | 404 | 360 | 716 | 576 |
| Actuator | 588 | 256 | 736 | 576 |
| Gateway | 1292 | 936 | 1288–1296 | 1132 |

[逐次结果和表 VIII 差值](../results/2026-12-18-acceptance/active-final/comparison.csv)保留同时峰值 joint。Rust 对照列引用论文原版基线。原版 Actuator 每次重入空闲任务增加 72 B，不能用这里的 588 B 推断正常稳态。单独修正空闲任务恢复后，16 轮的空闲中断栈深均为 40 B。两套 RTOS 另做三种填充值、两轮冷启动，共 36 次启动、180 份 SRAM 快照、[234 个水位观察](../results/2026-12-18-acceptance/water-archive/stacks.csv)。

## 5. 干净构建、失败样例与处置

用 git archive 导出第十二轮到新的空目录，未复用旧 target 中的项目对象、ELF、Cargo 缓存或 CMake 构建目录。使用同一 Windows 主机和已装工具链，复用固定 Git 源码缓存、xPack 工具、Python 包、v86 及 BIOS、带哈希的 RTOS 源码压缩包。重新导出上游固定提交、解压并校验第三方源码。历史对照 rust-before 和 rust-split 按原脚本使用冻结的 ELF，当前版本均从源码构建。发现问题后将本轮工具修正放入该副本复测。[日志摘录](../results/2026-12-18-acceptance/validation.txt)保留版本、测试及失败信息。运行过程中的编译警告和机器路径已省略。

- **中文路径**　PYTHONUTF8=1 时 Windows GCC 输出的本地编码 CRT 路径被误按 UTF-8 解码，第一次编译中止。[cpp.py](../tools/cpp.py)改用 Windows 本地编码读取该命令，其他平台保持默认。修正后原版、评估版、演示版与修正副本均能构建。
- **未修改的 C++**　标准流程一次、复用镜像两次，均在浇水时超时，分别等待关阀消息、确认、关阀消息。Gateway 各次均完成 1000 个请求。保留原入口，不自动改用修正副本。[新增选项](../tools/reproduce.py) --corrected 明确启用已有 UART 和空闲任务修正，在独立目录输出，C++ 等待时禁用无效帧填充。修正流程两次通过。[标准流程摘要](../results/2026-12-18-acceptance/corrected-summary.json)沿用旧 Flash 节口径，不含 RAM 中 data 的初值。应用资源对照统一看第 3 节。
- **UART 专项**　[80 次串口实验](../results/2026-12-18-acceptance/final-eight/summary.json)含启动即发送 8 次、分片、土壤湿度、突发和浇水各 3 次，每版 20 次。未修改 C++ 通过 10 次，7 次空 FIFO 重入、3 次数据滞留。冻结的旧 Rust 通过 12 次，8 次启动清空输入。仅修 UART 的 C++ 和当前 Rust 各 20 次通过。未改作者仓库。
- **栈专项**　[独立复测](../results/2026-12-18-acceptance/final-seven/summary.json)保留原版、只修空闲任务的 C++、中间构建与当前 Rust。仅修空闲任务的 C++ 仍有 4 次超时，按原脚本重试后获得有效跟踪。初始化 RTOS 水位采集时 Zephyr Gateway 尚未生成，废弃该批次，所有镜像完成后另起目录完整采集。
- **其余回归**　默认和 fmt-http 各 37 项集成测试，全功能 39 项，各另有 1 项文档测试。格式检查、主机与 ARM Clippy、板级探针、六种生命周期镜像、装配与分配器对照、IA-32、FreeRTOS、Zephyr 及历史归档检查通过。各移植的 Gateway 各跑 1000 次，见[样本](../results/2026-12-18-acceptance/ports/rtt.csv)。部分工作并行，耗时数据只作完成证据。

## 6. 复查入口

在仓库根目录按 [README](../README.md) 和[移植说明](PORTS.md)准备工具。仅回放本次归档需要 Python 和 pyelftools，运行 python tools/acceptance/verify.py。它核对四个调度器镜像和各三份内存快照、六个应用镜像与快照，关联原版镜像与活动栈跟踪，并调用四个回放脚本。设备输出顺序仍需在线重跑。

以下为重新采集的等价顺序，使用新工作目录。未修改原版的 python tools/reproduce.py --offline 可单独运行，存在上述超时。控制台的历史演示程序也可能受原版接收问题影响。

```text
python tools/reference.py
python tools/cpp.py
python tools/cpp.py --uart
python tools/cpp.py --resume-idle
python tools/reproduce.py --offline --corrected
python tools/parity.py
cargo test --all-features
cargo clippy --all-targets --all-features -- -D warnings
cargo clippy --release --target thumbv7m-none-eabi --features retain-arm,clockless --example lifecycle -- -D warnings
cargo clippy --release --target thumbv7m-none-eabi --features print-probe --example lifecycle --example sensor --example actuator --example gateway -- -D warnings
python tools/audit/run.py --host
python tools/assembly/run.py
python tools/round12/compare.py
python tools/round12/arm.py
python tools/acceptance/run.py
python tools/acceptance/applications.py
python tools/rtos_sources.py
python tools/rtos_build.py
python tools/ports.py
python tools/rtos_water.py --rebuilt --out target/final-water
python tools/water_report.py --archive target/final-water --out target/water-archive
python tools/active_trace.py --series --rebuilt --out target/series
python tools/active_report.py --pack target/series/selection.json --out target/active-final
python tools/stack_trials.py --collect --pack --out target/final-seven
python tools/uart_trials.py --collect target/uart-new --out target/final-eight
```

验收时活动栈按 cpp、rust 和 freertos、zephyr 分两批采集再合并选择清单，以便等待 RTOS 编译。以上命令将四者顺序采集。运行目录相互独立，不覆盖已有归档。
