# R20 统一构件、平台与应用组装

后续 [R21 统一构件模型](R21.md) 增加第六种角色 lifecycle，并让六种角色共用带状态所有权和依赖约束的构件图。下文保留 R20 基线。

分支 research/route-a，基线 [R19 42d8a69](https://github.com/le-monde-bleu/tinkertoy-rs/commit/42d8a695bdc4b6ababe2c19547e84f0f19a05b09)。R20 是本轮架构重构的回归编号。[开发指南](DEVELOPER.md) · [原始归档](../../results/route-a-architecture/) · [安全不变量](INVARIANTS.md)

## 从应用入口看组装

以 [Pipeline](../../apps/pipeline/) 为例。开发者实现 run，声明它需要 Bindings、Queue、Pool 和 Tasks。开发者在 system.toml 中选择五个构件，任务控制器再接收调度器。SDK 在临时工程中生成具体类型与依赖。rustc 检查接口和静态断言，链接器按目标平台生成一个应用与内核共同使用的镜像。

~~~text
apps/<role>/system.toml + src/lib.rs
              │
       sdk/catalog.py         配置字段、依赖检查、具体类型、平台与入口
              │
       sdk/compose.py         临时 Cargo 工程、目标编译与运行
              │
    ┌─────────┴─────────┐
platforms/arm       platforms/ia32
    └─────────┬─────────┘
       platforms/shared       应用端口、采样会话、动态存储区
              │
   src/ 公共接口与构件  +  components/ 独立构件包
~~~

图中表示组装关系。运行时平台入口负责启动和异常处理。应用回调在任务上下文执行，异常路径通过服务和状态所有者更新队列。两个目标均静态链接，没有增加进程、特权级或硬件隔离。SDK 引导的 IA-32 应用运行在 CPL0。

| 目录 | 当前职责 |
|---|---|
| [src/system](../../src/system/) | 内核基础机制、运行时、模块接口、应用契约及栈几何检查 |
| [src/tasks](../../src/tasks/) | 任务、属性、控制器与生命周期 |
| [src/scheduling](../../src/scheduling/) | 事件表、调度器、事件处理策略与组合约束 |
| [src/storage](../../src/storage/) | 内存分配、堆和元数据布局 |
| [src/contracts](../../src/contracts/) | 域身份、请求、队列、传输协议及缓冲借用 |
| [src/services](../../src/services/) | 异步终态、协议转换及格式化输出 |
| [components](../../components/) | 原实验中的 table、fixed、scan、fifo、pool 提升为独立 Cargo 包。可在框架外实现同一接口 |
| [apps](../../apps/) | Monitor、Actuator、Gateway、Sampler、Pipeline 的业务入口和配置。reference 保留初始调度演示 |
| [platforms](../../platforms/) | ARM、IA-32 的异常、启动、服务适配和共享层。Sampler 固件入口已移出 tools |
| [sdk](../../sdk/) | 开发者配置、构件选择、目标编译、模板与扩展示例 |
| tools、tests、results | 实验驱动、功能测试与归档。发布应用无需引用实验源文件 |

[库入口](../../src/lib.rs)通过显式路径保留原有内核模块的公开名字。旧的 tinkertoy_rs::monitor 是演示应用，已迁到 apps/reference/monitor.rs，旧调用者需单独引用它。Cargo 的 example 名称保留，源文件由根 Cargo.toml 指定。旧版 before 构建仍用原提交中的 examples 和 ia32 目录。根目录两个 ARM 链接脚本保留给既有构建命令。

## 构件与适用边界

开发者可用同一个 manifest 在 ARM 和 IA-32 之间切换。SDK 的 catalog、plan、check、build、run 共用角色定义。ARM 使用 thumbv7m-none-eabi，IA-32 使用 i686-unknown-linux-gnu 的 core、静态重定位、rust-lld、Multiboot 和 v86，关闭 SSE/SSE2。平台入口仍保有不同的 ABI、栈预算与设备初始化。

- Monitor 与 Actuator 共享 [事件回调适配](../../platforms/shared/callbacks.rs)，同一业务包可运行于两端。Monitor 需要可替换的处理函数。Actuator 也支持固定表。服务允许的实际操作由平台检查。
- Gateway 选择紧凑或格式化转换。两端限制应用返回的初始化长度，应用仍负责写入有效内容。
- Sampler 使用[共享会话](../../platforms/shared/session.rs)处理帧、取消、超时、迟到数据和交付。共享双槽必须提供标签。ARM SysTick 和 IA-32 PIT 对应的 tick 不保证相同物理时长。
- Pipeline 把注册表、控制器、调度器、队列、池的选择开放到配置。内置组合与独立包组合在两个目标各输出 42。独立测试另在临时目录编写一个移动元素的队列，替换环形队列并复测。R15 的 32 个二选一组合及 3 个容量变体沿用同一类型生成函数。
- Pipeline 内的两任务控制器管理软件状态和模拟栈偏移。它不替换 CPU 的上下文切换代码。当前 SDK 支持五类应用签名，不能自动推导任意新角色的服务 ABI。内存算法、生命周期探针及底层调度策略仍可通过 Rust 类型、Cargo 和测试镜像使用，并未全部暴露成任意混搭的 TOML 字段。

## 发现与修复

1. IA-32 原启动路径对非 Monitor 应用屏蔽 IRQ0。新 Sampler 能处理串口命令，却一直等不到请求 3 的超时。为 Sampler 保留 PIT 后，带标签双槽的 42 对命令和单槽排空的 63 对命令在两端均通过。
2. IA-32 Actuator 在一批字节中收到开、关阀指令时，首个事件触发切换，剩余数据可能停在 COM1。协作式处理函数结束并且没有排队的下一处理函数时，先恢复父栈，再继续排空串口。测试一次提交 WATER、DRY、WET，检查 ACK，再验证缺水告警。没有把对端重发作为修复。
3. 清理路径时发现 Cargo 的构建输出仍在 target/debug/examples。修复主机控制器路径并重跑三板联动。源文件修改触发干净快照校验失败后，在最终源码上重新执行 SDK 和三次干净重建。一次 Cargo 临时目录创建被拒绝，复测使用获准的沙箱外环境。
4. R19 没有改变产品代码，原检查要求镜像段逐字节一致。本轮改变了代码及路径。保留 R19 的一致性判据，R20 逐段记录两侧地址、长度、原始及路径归一化相等性，同时检查镜像清单、段集合、运行轨迹与资源预算。两阶段都保留原始 ELF。

## 验收与资源

[16 对原有镜像](../../results/route-a-architecture/paper/images.csv)按相同角色、目标和编译选项重建。ARM 为镜像 Flash 与静态 RAM，IA-32 为 PT_LOAD 文件字节与加载字节，后者含代码，不等同于独立静态 RAM。下表仅列有变化的镜像，单位 B。

| 目标与镜像 | 文件开销 R19 → R20 | 文件变化 | 静态或加载变化 |
|---|---:|---:|---:|
| ARM Monitor | 5675 → 5605 | −70 | 0 |
| IA-32 Actuator | 10766 → 10878 | +112 | +112 |
| IA-32 Dynamic | 32930 → 33022 | +92 | +92 |
| IA-32 Gateway | 9626 → 9498 | −128 | −128 |
| IA-32 Kernel | 12058 → 12098 | +40 | +48 |
| IA-32 Lifecycle | 15662 → 15722 | +60 | +52 |
| IA-32 Monitor | 11478 → 11510 | +32 | +32 |
| IA-32 Retained | 33050 → 33134 | +84 | +92 |

[逐段结果](../../results/route-a-architecture/paper/sections.csv)显示 IA-32 Actuator 的 .text 增加 48 B、.rodata 增加 64 B。Dynamic、Kernel、Lifecycle 的 .text 长度未变。路径迁移也改变了只读数据，文件增量不能全部解释为执行逻辑成本。

[194 项指标](../../results/route-a-architecture/resource-delta.csv)中 177 项不变。除上表 15 个非零项，原有模块组合镜像的内置和外部版本分别减少 68 和 72 B Flash。三款 ARM 应用[联合活动栈](../../results/route-a-architecture/active.csv)维持 328、240、912 B。IA-32 未单独测量任务栈。40 行构件对照中三个 Monitor 路由各减少 70 B Flash。20 个串口配置与 34 个归因配置的资源指标均不变。

[独立包对比](../../results/route-a-architecture/sdk/package-delta.csv)中 Monitor −2 B，Gateway +4 B，其他包无变化，静态 RAM 和栈水位均未变。Gateway 三次干净构建为 7504、7500、7500 B，不能把 4 B 判定为稳定增加。独立包与原生构建分开报告。

[双平台表](../../results/route-a-architecture/platforms/matrix.csv)包含 10 种配置共 20 次运行，扣除各自启动帧后收发序列逐字节相同。另有两次自定义队列运行和两项拒绝验证。[外部构件记录](../../results/route-a-architecture/platforms/extension.json)保留第三方包源码和失败判据。新 Pipeline 无 R19 同名基线。独立构件组合与内置组合的 ARM Flash 为 12137 / 14449 B，IA-32 文件为 11841 / 17201 B，五项选择同时变化，不能对单个构件做归因。

## 复现

沿用 R19 的 Python、Rust、QEMU、v86、参考归档及两种 Rust 目标。全部回归从仓库根目录分组执行，最终 56 条命令全部退出 0。覆盖默认、fmt-http、全特性 81/81/83 项，Clippy、ARM、IA-32、原版 C++、调度、服务路由、生命周期、模块组合、UART、SDK、冷启动、机制归因和 18 次异常跟踪。实板、物理时延、DMA 停止和能耗未测。

~~~powershell
python tools/route_a/regress15.py --r20 check
python tools/route_a/regress15.py --r20
~~~

第一行复核现有归档。第二行刷新完整实验。旧阶段复现时应检出相应提交以匹配源文件摘要。新增实验不会将 R19 归档覆写为当前结果。
