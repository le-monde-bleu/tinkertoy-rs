# P4 独立系统组装工程

每个系统在 systems 下有独立的 Cargo.toml、Cargo.lock、工作区和二进制入口。应用只实现业务函数。系统选择应用和内核构件，负责把任务入口、服务路由和异常返回接起来。各系统共用源码目录，独立构建的含义是无需根包、其他系统或其他应用源码。

## 先构建一个系统

在仓库根目录执行。需要已安装 thumbv7m-none-eabi 和 i686-unknown-linux-gnu 标准库、rust-lld 和 Python 3.11 以上版本。脚本离线使用锁文件，并打印 ELF 路径。

~~~powershell
python tools/system_build.py monitor --arch arm
python tools/system_build.py gateway --arch ia32
python tools/system_build.py lifecycle
python tools/system_build.py --lint
python tools/p4_isolated.py
~~~

省略架构会构建两个目标，省略角色会构建四个系统。目标文件位于 target/systems/目标三元组/release/角色。IA-32 使用 i686 的 core 生成 Multiboot 裸机镜像，必须经过静态重定位、链接脚本、禁用 SSE 和整程序优化。单独使用 cargo build 的默认参数不足以生成可启动镜像。完整模拟器验证使用 tools/build.py、tools/ia32.py 和[追踪文档](TRACKING.md)中的命令。

## 组装关系

| 系统与清单 | 任务表示与调度 | ARM 控制器及入口 | IA-32 服务路由 |
|---|---|---|---|
| [Monitor](../../systems/monitor/Cargo.toml) | [Sensor](../../systems/monitor/main.rs)，共享栈、最高优先级抢占、四槽处理表 | [初始读数](../../systems/monitor/arm.rs)和[事件映射](../../systems/common/arm/events.rs) | [读数替换与周期事件](../../systems/common/pc/app_events.rs) |
| [Actuator](../../systems/actuator/Cargo.toml) | [Valve](../../systems/actuator/main.rs)，共享栈、FIFO 协作、四槽处理表 | [空闲启动](../../systems/actuator/arm.rs)和[阀门服务](../../systems/common/arm/events.rs) | [阀门状态与输入](../../systems/common/pc/app_events.rs) |
| [Gateway](../../systems/gateway/Cargo.toml) | Thread 携带独立栈与 Receive，Workers 管理三个翻译线程和 idle | [启动](../../systems/gateway/arm.rs)及[阻塞接收](../../systems/gateway/workers.rs) | [线程构造与唤醒](../../systems/gateway/pc.rs) |
| [Lifecycle](../../systems/lifecycle/Cargo.toml) | Controller、FreeList、Multi，支持单级与动态策略验证 | [创建、阻塞、唤醒及回收](../../systems/lifecycle/arm.rs) | [生命周期](../../systems/lifecycle/pc.rs)和[动态批次](../../systems/lifecycle/policies.rs) |

以 Monitor 为例，沿以下顺序读代码。

1. [清单](../../systems/monitor/Cargo.toml)选择 tt-monitor、tt-api、任务、内存、服务、执行和事件库。[main.rs](../../systems/monitor/main.rs)选择 Schedule、栈数、ARM 栈分配器及 PC 中断配置。Sensor 的具体组合见[执行库](../../components/execution/src/runtime.rs)。
2. [构建脚本](../../systems/common/build.rs)从包名选择条件编译项。ARM 的 [boot](../../systems/common/arm/mod.rs) 调用本系统 init，在 8 字节对齐的栈区上建立 idle 栈帧，再提交第一次读数。PC 的 [setup](../../systems/common/pc/mod.rs) 使用静态 4096 B 栈和 PIT。两种端口保留各自的启动时序。
3. [绑定](../../bindings/monitor.rs)把事件号映射到 reader、dry 和 wet，向[应用](../../applications/monitor/src/lib.rs)提供 Sensor 和 Output。应用通过接口申请替换 reader，绑定提交受限入口，服务映射检查入口并更新处理表。
4. ARM 派发器校验参数后通过 dispatch_with 调用所选 State 的 Mapper 实现。PC 派发器检查当前栈帧和写缓冲后调用 app::State 的 service、receive 或 tick。返回的栈指针交给平台恢复。共享栈事件只保存事件与恢复信息，无需为每个回调建立独立线程控制块。

## 扩展边界

新增同类系统可以从上述清单、main.rs、对应架构入口及绑定开始。新角色仍要在构建脚本、共享入口的条件编译和工具角色列表中登记。事件控制器、调度器、注册表、派发器和启动栈分配器的下游接口见 [P5 模块替换指南](MODULES.md)。应用与内核共享地址空间。依赖图、符号检查与栈帧检查分别验证不同性质，均不能证明任意第三方代码安全。

根包仍用于主机兼容测试、串口控制器和 IA-32 内核探针。旧的四个裸机 example 和 ia32/apps.rs 已退出构建，复跑历史命令须检出对应提交。系统的 Cargo 配置独立于根包，根包启用某个 feature 不会改变独立镜像。
