# P10.13 补充对照实验

冻结提交 `5a6c8c7e7ce31b2c6b75919f4ffa6acd8ee90f7d`。结论适用于三种浇水负载。与本地可运行 C++ 相比，P10.13 三节点的 Flash、非栈静态 RAM 和独立栈峰值之和都较小，栈预留预算却较大。Gateway 的端到端时延没有稳定胜负。未引入 P10.14 的传输优化。

## 口径与复现

对照 [Tinkertoy 论文](https://doi.org/10.1109/TCAD.2022.3198907) 图 8、13 和表 IV–IX。[冻结输入](results/inputs.json)与[六个 C++ 重建哈希](results/cpp-build.json)。C++ 原样用于静态比较，运行版用 [UART 与 Actuator 空闲现场修正](../tools/cpp.py)，原作者目录保持原样。`p9` 是测试脚本对当前 Rust 镜像的历史标签，`p9.json` 的 pinned 字段指向历史参照，实测 ELF 按 SHA-256 对齐 [P10.13](../p1013/results/unified.json)。

论文使用 50 MHz LM3S811、ARM Fast Models、GCC 10.2.1。本地统一使用 Windows x64、xPack QEMU 9.2.4、LM3S6965EVB、Cortex-M3、UART1 回环，GCC 11.3.1 和 rustc 1.82.0。Zephyr 2.7.6 的 qemu_cortex_m3 默认预留超过 8 KiB SRAM，故四者一同改用 64 KiB SRAM 板型，保留各自链接布局。P10.13 和 C++ 仍按 8 KiB 布局。不能由此声称当前 Zephyr 配置能装入论文板型。

FreeRTOS V10.4.3 用事件组，Zephyr 禁用用户态并用二值信号量。两者在 [历史移植](../rtos/tasks.rs) 上通过 [Port](ports.rs) 调用与 P10.13 相同的三个应用和协议。输入线程加三个处理线程，Monitor 每次睡眠 100 ms，原版和 Rust 事件内核按各自节拍触发。比较顺序、输入和可观察输出，不比较采样周期。C++ 的应用代码、RTOS 线程入口和编译选项仍有差异。RTOS 的 Rust 适配层使用 opt-level=s，系统 C 代码沿用 [原配置](../tools/rtos_build.py)。[依赖和配置哈希](results/ports.json)。

在仓库根目录执行。沿用 [第一阶段工具链](../phase1/README.md)，另需同级 tinkertoy-rs/target/rtos 中的三个固定源码包及 python 工具目录。脚本只在独立目录生成移植副本、构建缓存与探针。实验脚本按冻结工具源码适配，修改历史驱动需重审。以下脚本需开启 Python 断言。

```powershell
$work = Join-Path $HOME ("tt-five-" + [guid]::NewGuid().ToString("N").Substring(0,8))
python -B experiments/compare/build.py $work base ports
python -B experiments/compare/source.py $work
python -B experiments/compare/loop.py $work
python -B experiments/compare/measurements.py $work trace freertos zephyr
python -B experiments/compare/layout.py $work
python -B experiments/compare/measurements.py $work rtt guest
python -B experiments/compare/verify.py "$work/out"
```

仅重放归档用 `python -B experiments/compare/verify.py`。不需要 QEMU 或编译器。离线检查覆盖数据内部一致性，不能代替重新构建。

## 1　组装工作量

[逐文件与逐段清单](results/cost.json)由 [source.py](source.py) 统计非空非注释物理行，含单独的括号。按表 VI 的职责取 Rust 内核侧切片，合并由同一 Events 声明承载的调度、控制块与控制器，不为共用代码虚构独立行数。Gateway 的共享 Readers 含 FIFO 调度选择、状态、创建与阻塞、按字读取和接收唤醒。共享代码按每节点独立交付重复计，仓库合计去重。

|节点|论文表 VI|Rust 内核侧|其中状态 / 映射 / 分派 / 中断 / 初始化与启动 / 共享|本地 C++ 节点源码|Rust 节点源码|
|---|---:|---:|---|---:|---:|
|Monitor|65|105|6 / 19 / 8 / 16 / 24 / 32|384|164|
|Actuator|90|107|6 / 21 / 8 / 16 / 24 / 32|398|164|
|Gateway|122|143|3 / 27 / 24 / 3 / 22 / 64|394|176|

末两列扩展到每节点的完整接线与服务适配。C++ 核对 Kernel-Moisture、Kernel-Actuator、Kernel-Gateway 的 Main、Syscall 和 Event/Thread 专用文件，排除 Bootloader、UART、CMSIS、User、Message、CoAP。Rust 含对应入口、端口与 lib 中对应路径，排除通用库、apps 和 protocol。仓库合计 C++ 1176 行，Rust 452 行。原版节点各带切换适配和部分重复模板，Rust 将其下沉到公共底座，另外显式检查调用者、槽位与帧完整性。论文未公开逐行清单，窄口径只能近似。不能把宽口径差额当作开发工时或语言收益，也不能称三个节点都可在百行内组装。

## 2　Buddy 元数据

[ARM 目标文件探针](results/buddy.json)以树层数 L=3…12 统一计数，基本块 16 B，C++ BinaryBuddyAllocator 的 MaxOrder=L−1，Rust [Buddy](../../modules/src/memory/mod.rs) 叶数为 2^(L−1)。共 2^L−1 个节点，每节点 1 bit。对比 C++ StaticBitVector、Rust 数组字段及两边完整对象，均不含被管理区域、外层借用包装和分配凭证。

|L|C++ 位图 B|Rust 位图 B|两者各自对象 B|论文 Linux 估算 B|
|---|---:|---:|---:|---:|
|3|4|1|12|48|
|5|4|4|12|80|
|8|32|32|40|128|
|10|128|128|136|160|
|11|256|256|264|176|
|12|512|512|520|192|

Rust 小位图节省的字节被对象对齐抵消。论文图 8 以 2^(L−3) 对照 16L，交叉发生在 10 与 11 层之间。论文的最大阶与阶数表述容易相差一层，故同时给出源码参数。Linux 列仅复算论文模型。此处没有运行 Linux，也没有在浇水镜像中启用 Buddy。

## 3　浇水闭环

[主机桥接](loop.py)同时启动三台 QEMU。先用初始干燥、湿度 65 验证一次开关确认，再做三轮缺水与恢复。每轮设水量 0、湿度 25，转发 Monitor 发出的 DRY，收到 Actuator 的 EMPTY 后由主机将告警类型和轮次编码到 POST 负载，Gateway 转换并交给主机 HTTP 校验端。随后补水、湿度 65 → 25 → 65，要求再次收到 ACK。先前未打开时若多发 ACK 会打乱后续预期序列。

[C++](results/loop-cpp.json)、[Rust](results/loop-rust.json)、[FreeRTOS](results/loop-freertos.json)、[Zephyr](results/loop-zephyr.json) 每套 62 次收发，4 次 ACK、3 次 EMPTY、3 次 54 B HTTP。仅归一化启动帧中的栈地址后序列相同。主机模拟传感器、转发和服务器收包，未实现物理阀门反馈、设备端 CoAP 封装、网络栈或 HTTP 反向代理。只验证有序负载下的可观察协议。

## 4　内存与活动栈

[ELF 分配节](results/layout.json)按文件有内容的 SHF_ALLOC 节计 Flash，含初始化数据。SRAM 排除 .stacks 及节内已识别的栈区域。预算为非栈静态 RAM 加已知栈预留，C++ 与 Rust 每任务含 16 B 头或间隔。忽略链接空洞、未用池及额外动态分配。Zephyr Monitor 节合计 8490 B，含空洞链接占用 8496 B。

|节点|论文 Tinkertoy / FreeRTOS / Zephyr 各自 Flash 与非栈 RAM，B|C++ 原样|C++ 运行|Rust|FreeRTOS|Zephyr|
|---|---|---|---|---|---|---|
|Monitor|2308/116 · 4808/672 · 11116/936|3269/216|3265/228|2190/80|3647/664|6174/1066|
|Actuator|2277/119 · 4845/888 · 8568/920|3056/213|3056/225|2096/64|3653/664|5726/1066|
|Gateway|3900/268 · 5976/792 · 10948/1032|4272/268|4264/268|3896/232|7188/752|9264/1157|

[分片输入](results/p9.json)每套 Monitor 3 帧、Actuator 21 帧、Gateway 9 帧。任务开始后逐指令记录 SP 变化，按 [重放规则](../tools/active_report.py) 保留挂起任务深度。识别 STMDB 软件保存的 32 B，Zephyr 存入线程控制块，避免重复计栈。RTOS 计 idle，Zephyr 启动 main 仅计预留。各格为内核峰值 + 各任务独立峰值之和 = 总和，括号内依次为同一时刻联合峰值、含栈 RAM 预算，均为 B。

|节点|论文表 VIII 三系统总和|C++ 运行|Rust|FreeRTOS|Zephyr|
|---|---|---|---|---|---|
|Monitor|292 / 472 / 768|84+320=404 (404,2292)|64+304=368 (344,3168)|80+612=692 (664,6296)|80+480=560 (440,8490)|
|Actuator|280 / 528 / 680|84+216=300 (300,2289)|72+176=248 (248,3152)|80+632=712 (684,6296)|72+480=552 (424,8490)|
|Gateway|1144 / 1272 / 1552|84+1208=1292 (1012,5452)|136+888=1024 (1000,6440)|80+1332=1412 (1384,6384)|72+1176=1248 (1120,8581)|

三个 Rust 镜像比本地运行 C++ 分别少 1075、960、368 B Flash。相对论文只少 118、181、4 B。编译工具链和链接输入有显著影响，原样与运行修正之间最多只差 8 B。C++ 另含可写向量表，Rust 用 Flash 向量和静态任务布局。Rust 预留 2048 B 内核栈，C++ 为 1024 B，因此按预算计算 Rust 均更大。

事件内核共享任务栈，RTOS 按输入、三个处理线程和 idle 分担。论文 Zephyr Monitor 采用共享工作队列，本地采用独立 reader。Gateway 的 Rust 任务峰值为 96+3×264，C++ 为 128+3×360，Rust 内核峰值反而多 52 B。联合峰值只差 12 B。活动深度取决于中断落点和采样负载，不能直接用来缩减预留栈。

另在 LM3S811EVB 以相同镜像执行 `python -B experiments/p10/trace.py $work` 可交叉检查。请在 base 后、主测前将其输出的六对 JSON/GZ 移出 out，避免驱动按镜像哈希命中缓存。[本轮 811 摘要](results/check811.json) 中六个独立峰值之和与主测相同，C++ Gateway 联合峰值为 1068 B，主测为 1012 B。两个样本不能区分中断时机与板型贡献。

## 5　Gateway 执行性能

[无插件 RTT 原始纳秒](results/rtt.json) 与 [独立指令测量](results/guest.json) 各 4×1000 次。每种测量分别启动 10 组，每组每系统预热 10 次后计 100 次，相邻两组反向，下一对轮换首位。主机单在途发送 32 B CoAP 并逐字节核对 54 B HTTP，计时含主机套接字和模拟器。表 IX 的 Tinkertoy、FreeRTOS、Zephyr 中位数分别为 0.67、0.69、0.69 ms。只在本机组内比较。

|系统|最小 ms|中位 ms|均值 ms|样本标准差 ms|P95 ms|最大 ms|
|---|---:|---:|---:|---:|---:|---:|
|C++ 运行|3.418|3.967|4.136|0.527|5.130|6.585|
|P10.13|3.370|4.066|4.292|0.710|5.842|7.724|
|FreeRTOS|3.420|4.046|4.156|0.499|5.159|6.948|
|Zephyr|3.402|4.050|4.206|0.550|5.319|6.966|

Rust 全样本中位数比 C++ 高 2.49%，P95 高 13.9%。逐组比较中位数，Rust 五组快、五组慢，配对差范围 −0.296 至 +0.827 ms，不能宣称稳定快慢或等效。

|客体指令中位数|首读至末读|末读后至首写|首写后至末写|首读至末写|全窗均值|
|---|---:|---:|---:|---:|---:|
|C++ 运行|524|2195|424|3143|3159|
|P10.13|939|2545|597|4081|4165|
|FreeRTOS|618|1234|530|2382|5573|
|Zephyr|508|1157|530|2195|2244|

[插件](../phase1/uart.rs) 要求每次 UART1 DR 恰好 32 读、54 写。四个序号 a,b,c,d 对应首读、末读、首写、末写。分段 b−a+1、c−b、d−c，包括期间等待、异常和调度，排除首读前和末写后路径。各列独立统计。FreeRTOS 接收段 P95 为 18346 条，全窗均值受长尾影响，不能按中位数称其总工作量最小。

P10.13 全窗中位数多 938 条（+29.8%），三段分别多 415、350、173 条。原版 Kernel-Gateway/Sources/ThreadDispatcher.hpp 通过等待线程接收请求向目标缓冲写入。Rust [Readers::drain 和 word](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 先保存完整帧，[worker](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs) 再经 8 次 WORD 服务读取，发送经过受检分块。RTOS 适配器通过原子帧槽、唤醒和直接 MMIO 传输，应用虽相同，服务边界不同。这些源码差异能解释额外工作的方向，各段还含 UART 到达间隔与调度，不能把每条差额都归于安全检查，也不能将指令数换算成实机周期。

本轮保留 P10.13 的可信边界及单向依赖。比较端口中的 FFI、MMIO 与 QEMU 插件均在实验侧。未改生产代码，未重复 IA-32、Miri 或 P11 的契约验证。
