# IA-32、FreeRTOS 和 Zephyr 的构建与测试

第四轮在 Windows x64、Python 3.12、Rust 1.82、ARM GCC 11.3.1、QEMU 9.2.4 和 Node.js 26.13.1 上验证。项目目录与第三轮相同，工具链按 [README](../README.md) 准备。在仓库根目录执行下列命令。首次构建需要联网。第三方源码、构建工具和生成的镜像均位于 target 下，cargo clean 会清除它们。

## 复核已有记录

```powershell
python tools/verify_ports.py
```

离线核对归档文件的 SHA-256、三套控制器日志、样本序号、中位数和静态 RAM 扣减。文本使用 LF 归一化。当前机器留有本轮九个原始 ELF 时可追加 --images，重新解析各段、栈符号和二进制哈希。不同路径或工具链重建的镜像可能有不同哈希。本轮仅在仓库归档日志、样本、配置及测量摘要。

## 从源码运行

```powershell
rustup target add i686-unknown-linux-gnu thumbv7m-none-eabi
python tools/ia32.py
python tools/rtos_sources.py
python -m pip install --no-deps --target target/rtos/python -r rtos/requirements.txt
python tools/rtos_build.py
python tools/ports.py
```

每一步成功退出后再继续。若只需要 FreeRTOS，执行 `python tools/rtos_sources.py --free` 和 `python tools/rtos_build.py freertos`，无需 Zephyr 的 Python 依赖。只重编 Zephyr 时用 `python tools/rtos_build.py zephyr`。CMake 和 Ninja 由项目内的 Python 包提供，Zephyr 使用手动指定的 CMSIS 模块。脚本将镜像分别写入 target/ia32、target/freertos、target/zephyr。

[源码下载脚本](../tools/rtos_sources.py)固定提交和下载归档摘要。FreeRTOS 采用 [V10.4.3](https://github.com/FreeRTOS/FreeRTOS-Kernel/tree/9c048e0c71ee43630394981a86f5265bc57131e4)，Zephyr 采用 [v2.7.6](https://github.com/zephyrproject-rtos/zephyr/tree/6ed0a3557f9bc6fc20c9381394579c4390a8c3bf) 及其 [west.yml](https://github.com/zephyrproject-rtos/zephyr/blob/6ed0a3557f9bc6fc20c9381394579c4390a8c3bf/west.yml) 所指定的 CMSIS。两套 RTOS 版本是本次复现的选择，作者使用的精确版本和配置未知。

## 测试入口

| 命令 | 验证内容 |
|---|---|
| `python tools/ia32.py` | 构建五个 ELF。独立内核验证中断、时钟抢占和 Ring 3 返回。生命周期镜像验证非法入口回滚与六轮栈复用。三个应用在 v86 联动 |
| `python tools/pc_test.py` | 仅运行已编译的 IA-32 生命周期和三应用联动，使用 ARM 测试的消息与 HTTP 预期值 |
| `python tools/ports.py` | 对每个平台依次进行 50/51/30/29 阈值、网关错帧与分段、三帧连续请求、二进制负载、Rust 控制器联动及 1,000 次往返实验 |
| `python tools/ports.py zephyr` | 单独验证指定平台，同样接受 ia32 和 freertos。完整运行时自动汇总到 target/ports，单独运行时只更新该平台的 times.json |
| `python tools/console.py --ia32` | 交互控制器。可换用 --freertos、--zephyr，省略则为 ARM Rust。加 --test 自动驱动。命令含义见[验证手册](VALIDATION.md) |

## 运行条件

- IA-32 使用 i686 的 core、静态链接和 Multiboot，引导后不依赖 Linux。应用使用同级中断帧和 4 KiB 任务栈，覆盖原案例实际用到的服务。COM1 传协议消息，COM2 的首次空闲标志用于避免桥接器提前发送。端口仅监听回环地址。
- FreeRTOS 使用 LM3S811EVB，静态分配，UART1 中断用任务通知唤醒输入线程，处理线程通过 Event Group 等待事件。Zephyr 使用 qemu_cortex_m3 对应的 LM3S6965EVB，关闭用户空间，输入和处理线程均使用二值信号量。两者共用 [Rust 应用](../rtos/tasks.rs)，C 层负责 RTOS 接口、线程配置及中断注册。
- 两套 RTOS 各分配四个 1 KiB 应用栈，分别对应一个输入线程和三个处理线程。Monitor 每 100 ms 采样，IA-32 使用约 100 Hz 的 10 个 PIT 节拍。这里加快了采样，未复现 ARM 原始采样周期。模拟器时钟和主机时间不能互换。
- 网关测量先发送一次预热请求，再依次发送 1,000 个 32 字节请求。逐个校验 54 字节响应，记录主机从发送到读完的毫秒数。只有网关实验用于 RTT 统计。三平台使用不同模拟器或机器型号，结果包含宿主调度、回环传输与串口桥接开销。
- 汇总按 ELF 的 PT_LOAD 计算文件字节数与装载字节数。RTOS 的静态 RAM 取从 SRAM 起点到最高装载地址末端的跨度，扣除[摘要](../results/2026-12-18-ports/summary.json)列出的栈符号。FreeRTOS 链接脚本保留的 1 KiB MSP 在跨度外。Zephyr 的主线程、空闲、ISR 和应用栈均在跨度内。动态栈水位按下一节单独测量。

## 第五轮动态栈水位

复核已归档数据只需 Python 标准库。第一条命令检查正式数据，第二条检查单独归档的试跑数据。

```powershell
python tools/water_report.py
python tools/water_report.py --pilot
```

重做测量需先构建六个 RTOS 镜像，使用项目内 xPack QEMU、arm-none-eabi-gdb 和 .emu 中的 pyelftools。以下命令以新目录为例，已有的完整采样或归档不会被覆盖。

```powershell
python tools/rtos_water.py --out target/water-new
python tools/water_report.py --archive target/water-new --out target/water-report
python tools/water_report.py --out target/water-report
```

默认核对第四轮的 ELF 哈希。若有意测量另行构建的版本，可给第一条命令加 --rebuilt，汇总会标明各镜像是否匹配。两组测量也可以用 --trial 1 和 --trial 2 分开执行到同一个新目录。各组都包含三种标记和六个镜像，汇总前须完成两组。新构建须保持相同栈大小、符号、启动过程和任务布局。

[采集器](../tools/rtos_water.py)从 ELF 读取栈地址和断点，GDB 经回环地址控制单台 QEMU。GDB 不再自行加载符号，启动日志中的 No executable 提示符合这种用法。FreeRTOS 的 MSP 边界来自向量表首项与 [free.ld](../rtos/free.ld) 预留的 1 KiB。每次保存完整的 8 KiB 或 64 KiB SRAM。

| 快照 | 采集点 |
|---|---|
| seed | 任务栈填充后，任务创建前。FreeRTOS 的 MSP 已执行部分启动代码 |
| boot | 首次进入 run_task，重新填充中断栈之前 |
| reset | 只重新填充中断栈后，CPU 仍暂停在同一条指令 |
| ready | 第一次进入空闲线程 |
| final | 指定负载和响应校验结束，QMP 停机 |

[离线脚本](../tools/water_report.py)检查压缩包 SHA-256 和 CRC、每份快照长度、栈范围和重叠、任务栈初始填充、重新填充前后任务栈内容一致性。stacks.csv 各阶段列为字节跨度。peak 对中断栈取 ready、final 较大值，其他栈取 boot、ready、final 最大值。untouched 为容量减去 peak。summary.json 的 irq_boot 单列重填前的中断栈跨度。原始快照和统计口径见[追踪文档](../TRACKING.md)。
