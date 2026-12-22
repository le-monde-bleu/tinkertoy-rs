# 复核 2026-12-18 的实现

在项目根目录运行。已有环境可以跳过安装。三套应用与动态线程实验共用 Rust 1.82、thumbv7m-none-eabi 和 QEMU LM3S811EVB。IA-32 探针另需 Node.js、npm 及 i686-unknown-linux-gnu 的 core 库。实测 Node.js 26.13.1。安装与 C++ 依赖导出步骤见 [README](../README.md)。

第四轮另见[跨平台验证](PORTS.md)。下列命令仍可重做第三轮的检查项目，IA-32 脚本额外构建三个应用和动态线程实验。

## 按顺序重做

```powershell
rustup target add i686-unknown-linux-gnu
python tools/reproduce.py --offline 2>&1 | Tee-Object -FilePath target/compare.log
if ($LASTEXITCODE) { throw "comparison failed" }
python tools/parity.py 2>&1 | Tee-Object -FilePath target/parity.log
if ($LASTEXITCODE) { throw "parity check failed" }
python tools/archive.py my-run
python tools/verify_archive.py my-run
```

新环境第一次运行去掉 --offline 以导出固定版本。首次运行 parity.py 会在 target/ia32 安装 v86 0.5.494 和下载指定版本的 SeaBIOS，校验 BIOS 的 SHA-256。--offline 只管标准对照流程。两套流程的 --built 都需要上一轮留下的对应固件。对照、扩展测试与归档之间不要手动重建或单独测试同名镜像，否则 ELF 和水位快照可能不匹配。归档工具拒绝写入已有目录。

## 分开验证

| 命令 | 预期结果 |
|---|---|
| `cargo test --test parity` | 4 项通过。块内分配与合并、单字节属性、事件绑定、分级反馈调度 |
| `python tools/build.py --probes` 和 `python tools/build.py --stack-exp` | 构建生命周期验证镜像和三个栈实验镜像 |
| `python tools/probes.py` | 先核对真实 C va_list 调用的四对 UART0 输出及长度，再验证动态线程六轮。需先导出 TinkerLibrary，安装 ARM GCC。再用两种实现各三套镜像逐一校验启动栈地址，需预先运行 `python tools/cpp.py --eval` |
| `python tools/console.py --test` | 同时连接三台模拟板，检查启动、干湿告警转发、确认回送、缺水、补水、网关请求和有序退出 |
| `python tools/ia32.py` | 端口 0x3f8 输出 `TRAP A>B>A:42 PIT EXIT R3:43 RX? IRQ4 PASS`。收到 RX? 后脚本向 COM1 发 Z，IRQ4 完成接收 |
| `python tools/verify_archive.py 2026-12-18-ia32` | 核对 36 份镜像、内存快照和打印记录的哈希、栈地址布局、12 个栈块头、三组计时统计和文档链接，无需启动模拟器 |

单独运行 `python tools/cpp.py --demo` 再运行 `python tools/board.py demo 10` 可核对开启格式化打印的上游配置。扩展流程的 --built 也需要这组镜像。Demo 的 Monitor 与 Actuator 均使用 QEMU 指令计时，后者没有活动定时器，QEMU 会给出提示。Gateway 仍使用宿主时钟。ARM 生命周期镜像中的 C 对照调用只在 tools/build.py --probes 时链接。改动 IA-32 后另运行 `rustfmt --edition 2021 --check ia32/kernel.rs`。

## 交互控制器

运行 `python tools/console.py`，看到 ready 后逐行输入。只使用回环地址，关闭控制器会结束它启动的三台 QEMU。控制器也可独立运行，参数依次为 Monitor、Actuator、Gateway 的 UART1 本机 TCP 端口。手工操作模式使用模拟板的正常时钟，需要等待采样。默认 ARM 自动测试对 Monitor 和 Actuator 启用指令计时。Gateway 保留正常时钟。

| 命令 | 行为 |
|---|---|
| `soil 65` | 修改土壤湿度，范围为 0 至 100。启动时默认为干，超过 50 后发湿告警并关阀 |
| `water 0`、`water 1` | 将余水状态设为空或有水 |
| `dry`、`wet` | 直接向 Actuator 注入事件。无水时 dry 触发 empty。阀门从开到关才会收到确认 |
| `coap` | 进行一次固定样例请求并核对 54 字节响应 |
| `gateway 1000 1` | 运行 1000 次请求，间隔 1 ms，输出最小值、中位数、均值、最大值和总体标准差 |
| `exit` | 停止接收线程并退出 |

原版控制器收到缺水告警后输出状态，Gateway 的协议实验通过单独的请求命令驱动。这里保持相同分工。控制台命令的计时含三台同时运行的模拟设备，与只运行单台 Gateway 的 [归档计时](../results/2026-12-18/rtt.csv) 分开看。

## 失败如何定位

- 等待转发超时时先看启动消息、串口消息类型和最后一次接收位置。交互控制器不注入恢复数据。标准对照脚本如有填充会写出 invalid-magic padding。
- 线程验证先检查 [lifecycle.rs](../systems/lifecycle/arm.rs) 的输出序列。子线程启动后主动阻塞，父线程才能打印 parent，子线程恢复并返回后才会出现 exit。槽号必须回到 1。
- 栈水位异常先核对 .stacks 节。旧版每个栈占 1,024 字节，新版每个栈另有 16 字节块头。工具按本项目两种固定布局解码，改变栈大小后要同步调整测量脚本。

