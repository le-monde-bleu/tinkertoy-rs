# P9 三应用同功能核对

每个应用核对五个镜像。P9 与 N30 分别运行在 ARM QEMU LM3S811EVB 和 IA-32 v86，另在 ARM 运行修正后的历史 C++ ELF。复用 N30 提交 `b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92` 的 `examples/n15` 默认配方。通过条件为各自通过固定预期输出，且五个镜像的输入、分片位置和归一化输出相同。

## 任务与服务

|应用|任务和状态|业务服务及事件|
|---|---|---|
|[Monitor](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/monitor.rs)|空闲入口与三个事件共享一栈。初值 0，先等干，通知后交替等湿和干|时钟采样，串口更新湿度。16 替换采样处理器，17 投递通知，18 返回，19 读数|
|[Actuator](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/actuator.rs)|空闲入口与开阀、报警、关阀三个协作事件共享一栈。初始有水且阀门关闭|串口收命令。17 投递报警，18 返回，19 读水量，22 和 23 开关阀门|
|[Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs)|0 号空闲，1–3 号为同优先级转换线程，各有独立栈和 32 B 输入区。等待 FIFO 和运行队列分开|16 启动，17 阻塞接收，18 按字读取，串口中断填满后唤醒。只允许当前读者访问自己的完整帧|

三个配方都使用底座 4 号输出。服务号按配方解释。应用只依赖 [irrigation-protocol](../../apps/protocol/src/lib.rs)，无底座、栈地址或设备句柄。

## 固定序列

- Monitor 启动问候后首次报告 DRY。发送湿度 65、25、65，分别在第 1、3、5 字节后断开，预期 WET、DRY、WET，最终等干。ARM 保持 N30 每 5000 拍采样，IA-32 每 10 拍。额外主机检查 30 与 50 的等号边界。
- Actuator 执行八轮 DRY、WET，每轮只收到一次 ACK。设水量 0 并发 DRY，预期 EMPTY。恢复水量 1，重复 DRY、WET，预期 ACK，最终阀门关闭。共 21 帧，另由主机覆盖重复设置不重复确认。
- Gateway 连续发送九个 32 B 参考 CoAP 帧。POST、localhost、10086、/moisture，末尾小端负载依次为 0 至 7 和 `0x80ffabcd`。每次预期 54 B HTTP 结果，包含四字节原始负载。逐请求等响应。主机另测 GET、PUT、坏帧、短输出区，并用四轮 96 B 连续输入检查三个等待者及无归属的下一字节。

[原始记录](results.json)按十六进制保存每帧、切分位置和全部输出。每帧分两段，间隔 12 ms。Monitor、Actuator 只将启动问候的字节 4–7 栈基址归零，保留魔数、编号及所有业务字节。Gateway 无问候，完全按字节核对。每次末尾另观察 80 ms。输出长度分别为 40、88、486 B。[审计](audit.json)复核 15 个镜像哈希、同输入及同输出。

## 原版与补丁来源

|版本|证据与使用方式|
|---|---|
|作者原样|[原始 Actuator ELF](../../results/2026-12-18/cpp-actuator.elf) 与[历史栈记录](../../results/2026-12-18-stack/summary.json)中的 cpp-actuator-4 哈希一致。原始分片实验 cpp-split 三次均出现 empty-reentry。本轮不把未修正版本计入 15 次通过数|
|UART 修正|[patch_uart、patch_gateway](../tools/cpp.py)及[分片读取代码](../tools/uart_rx.hpp)。事件端保留半帧，不主动清除下一帧的 RX；网关在无读取者时屏蔽 RX，入队时重新使能。[历史分片记录](../../results/2026-12-18-uart/summary.json)中 cpp-uart-split 三次通过。本轮 Monitor、Gateway 使用该变体|
|Actuator 空闲恢复修正|[patch_idle](../tools/cpp.py)跳过为空闲任务重建 trampoline。原样 4 轮、仅修正空闲恢复 16 轮在历史记录中的 user 分别为 720、216 B，轮数不同，仅用作根因背景。本轮 Actuator 使用 UART 与空闲恢复均修正的 cpp-uart-idle 变体|

三份 C++ 镜像取自[验收归档](../../results/2026-12-18-acceptance/accept-apps/)，沿用历史名称和构建记录。未修改作者源码，未重新编译 C++。审计单独记录各补丁函数和头文件的 LF 归一化摘要。P9 复核行为，不把历史测量当作当前开销。

## 重放

从工作树根目录运行，保持同级 N30 工作树干净，其 target 中需保留已固定的 QEMU、SeaBIOS 和 v86。构建产物在当前工作树的 target 下，脚本不会修改 N30 源码。不要设置调试用 P9_ONLY。

```powershell
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-irrigation --test roles
$run = node experiments/p9/check.mjs ../tinkertoy-rs-open/target
if ($LASTEXITCODE) { throw "P9 trace failed" }
[IO.File]::WriteAllText((Join-Path (Get-Location) 'target/p9-run.json'), ($run -join "`n"))
python -B experiments/p9/audit.py target/p9-run.json
```

ARM 使用回环 TCP 串口。早期 Windows 标准输入注入时 Gateway 在不同帧位置超时，改用与 [board.py](../tools/board.py) 一致的连接后通过，未确定标准输入失效的底层原因。默认时钟下 N30 Monitor 在第二次湿度更新后一次超过 16 s。最终三种 ARM Monitor 统一使用 `-icount shift=8,sleep=off`，保留原分频和采样周期，按虚拟时钟验证。其他 ARM 配方不改变计时。无超时重发或补齐。不据此推断真实延迟、任意输入速率下无丢帧或物理设备可靠性。
