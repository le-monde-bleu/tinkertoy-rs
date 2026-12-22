# 从独立应用包构建 Cortex-M3 固件

以下命令在 tinkertoy-rs 根目录运行。需要 Python 3.11+（tomllib）、Rust/Cargo 和已安装的 thumbv7m-none-eabi 目标。构建使用离线模式。运行使用 QEMU 的 lm3s811evb。可用仓库 target 下既有的 xPack，或 PATH 上的 qemu-system-arm。复测实验还需要原有的 .emu、pyelftools 和工具链，见 [R17 验收](R17.md)。

## 第一个独立应用

~~~powershell
python sdk/compose.py new monitor ../garden
python sdk/compose.py check ../garden
python sdk/compose.py build ../garden
~~~

新目录包含三个文件。Cargo.toml 声明对框架库的路径依赖，src/lib.rs 导出 App，system.toml 选择角色和构件。目录须不存在，末段使用以字母开头的 ASCII Cargo 名。移动应用后检查路径依赖。check 只验证清单和包结构，build 还检查 Rust trait 和链接。产物为 ../garden/target/image.elf，也可用 -o 指定目标 .elf 文件。

打开 [Monitor 模板](../../apps/monitor/src/lib.rs)，read 决定何时投递通知，notify 决定发出消息后如何切换关注的阈值。保留两个方法的签名即可调整应用策略。框架保留中断处理、栈、注册入口和 SVC。无需传递函数地址。将 system.toml 中的 registry 从 full 改为 replace 可以裁掉注销能力。Monitor 依赖运行中重绑定，选择 fixed 会被拒绝。

~~~powershell
python sdk/compose.py run ../garden
~~~

run 重新构建并前台启动 QEMU，UART1 接到标准输入输出。这里传输二进制帧，直接在文本终端输入数字不会模拟传感器。Monitor 和 Actuator 启动时发送带栈地址的 8 B 帧。Gateway 等待 32 B 请求。采样器使用 [R16 串口协议](R16.md)。要复现有对端的自动交互，可执行下方 SDK 验收命令。

## 可选角色与入口

| 示例 | App 实现 | 清单字段与允许值 |
|---|---|---|
| [Monitor](../../apps/monitor/) | Monitor::read、notify，参数为 SensorPort 和 Watch | registry 为 full 或 replace |
| [Actuator](../../apps/actuator/) | Actuator::open、close、alert，通过 ValvePort 控制阀门 | registry 为 full、replace 或 fixed |
| [Gateway](../../apps/gateway/) | Gateway::handle 将 32 B 请求转换到 64 B 输出，返回有效长度或 None | formatter 为 compact 或 fmt，控制公共 translate 的实现 |
| [可取消采样器](../../apps/sampler/) | Sampler::sample 接收已提交的客户端号、序号和值，返回处理后的字节 | queue 为 Shift 或 Ring，protocol 为 Tagged、OneShot 或 Draining，shared 为布尔值，buffers 为整数 1 或 2，pool 为 slots 或 external |

接口见 [src/app.rs](../../src/app.rs)。每个应用是独立 no_std 库。公共 trait 按角色分开，调用者通过类型参数静态绑定。full 支持注册、替换和注销，replace 允许替换，fixed 使用固定表。采样器的 shared=true 和 buffers=2 表示要求两个并发等待，只接受 Tagged。队列负责可信终态传输，保持封闭。外部 Pool 只处理消费后的样本，两种存储职责不能互换。

## 新增峰值应用和位图缓冲池

~~~powershell
python sdk/compose.py new sampler ../peak
python sdk/compose.py new pool ../bitmap
Copy-Item sdk/extensions/peak.rs ../peak/src/lib.rs
Copy-Item sdk/extensions/bitmap.rs ../bitmap/src/lib.rs
~~~

在 ../peak/system.toml 中使用以下完整配置。backend 相对应用目录解析。

~~~toml
role = "sampler"
protocol = "Tagged"
queue = "Ring"
shared = true
buffers = 2
pool = "external"
backend = "../bitmap"
~~~

~~~powershell
python sdk/compose.py check ../peak
python sdk/compose.py build ../peak
~~~

[峰值应用](../../sdk/extensions/peak.rs)为两个客户端分别保留一个最大值。[位图后端](../../sdk/extensions/bitmap.rs)导出实现 Default 与 Pool 的 Storage。put 成功时分配未占用的唯一槽，take 取回并释放，非法或已释放键返回 None。本例需要两个可用槽，不满足容量的后端可能触发应用断言。切回内置后端时将 pool 改为 slots 并删除 backend 行。

## 自动复测

~~~powershell
python tools/route_a/regress15.py --r17 sdk
python tools/route_a/regress15.py --r17 check
~~~

sdk 组从当前框架快照重新创建独立包，运行四套模板、三种替代配置、峰值应用和基线。它不读取用户的 ../garden 或 ../peak 目录。需要完整 Git 历史中的 R16 提交和对应 before.zip。无本轮归档时先按 [R17 报告](R17.md)执行全套命令。仅验证现有归档可直接运行 check。

## 故障定位

- unexpected fields、字段类型错误或缺失时检查 system.toml。shared 使用 true/false，buffers 使用整数，二者不能互替。
- overlapping clients require wire tags 表示当前组合无法辨认乱序回复。保留并发需求时使用 Tagged。允许串行时再考虑单缓冲。
- E0277 表示包结构通过但类型不满足所选接口。检查 App 的角色 trait、Storage 的 Pool 实现及是否依赖同一份框架库。
- 新包模板包含 forbid(unsafe_code)。外部代码及依赖仍要审阅。该工具不隔离 Cargo 构建脚本，不提供进程隔离或运行时间保证，仅构建可信来源的软件。
