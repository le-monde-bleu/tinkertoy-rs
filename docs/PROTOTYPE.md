# tinkertoy-rs

用 Rust 复现 Tinkertoy 湿度监测内核的一条执行路径。核心库使用 no_std，禁止 unsafe，无堆分配，无第三方 Rust 依赖。已在 Windows、Rust 1.82.0 上验证。

## 运行

在此目录执行

```powershell
cargo run --example monitor
cargo test
cargo clippy --all-targets -- -D warnings
```

示例把两次模拟读数 25 和 65 放进 Timer。自定阈值为 40，低于阈值投递 Dry，否则投递 Wet。ReaderDone 表示读数任务恢复执行并结束。每次读数后清空待处理事件。

| 装配 | 第一次采样 | 第二次采样 |
| --- | --- | --- |
| Baseline | Timer → ReaderDone → Dry | Timer → ReaderDone → Wet |
| Monitor | Timer → Dry → ReaderDone | Timer → Wet → ReaderDone |

## 更换组件

参考论文第 IV 节、表 II 和 PDF 第 10 页表 IV，以及 [EventScheduler.hpp](https://github.com/0xTinkertoy/Kernel-Moisture/blob/74094b9b6563e9ecf1314f5107fd6a575af22367/Sources/EventScheduler.hpp) 和 [Main.cpp](https://github.com/0xTinkertoy/Kernel-Moisture/blob/74094b9b6563e9ecf1314f5107fd6a575af22367/Sources/Main.cpp)。

在 src/monitor.rs 修改类型别名即可静态装配。要单独观察创建事件时抢占的影响，可将 Monitor 改成 `Kernel<Event, Highest, Cooperative, 4>`，保留优先级队列，再运行主机示例。测试和固件校验按默认配置断言。

- src/kernel.rs 中 Policy 决定就绪队列顺序，OnCreate 决定新事件能否抢占当前任务。Highest 要求任务实现 Priority，Fifo 没有该约束。数字越大优先级越高，同级按入队顺序执行。
- Dispatch 每步返回 Done 或 Post。Done 固定取队首，空队列返回空闲。Post 携带新事件和恢复点。恢复点应保留原任务优先级。当前模型在投递点切换，依靠显式恢复点保存进度。
- 固定数组包含 4 个等待位，另有 1 个运行位。入队和取队首最坏均为 O(N)。满队列返回被拒事件，保留恢复点，调用方决定重试或丢弃。drain 适用于有限事件序列。
- tests/scheduling.rs 覆盖两种装配、溢出、空闲、同级顺序和协作式优先级调度。另有一个文档测试检查缺少 Priority 的类型会被编译器拒绝。

## Cortex-M3 指令模拟

本机已安装目标，模拟器依赖在项目 .emu 目录。新环境先运行

```powershell
rustup target add thumbv7m-none-eabi
python -m pip install --target .emu unicorn==2.1.4 pyelftools==0.33
```

构建和验证

```powershell
cargo rustc --release --target thumbv7m-none-eabi --example firmware -- -C link-arg=-Tfirmware.ld
python check.py
```

firmware.ld 限定 64 KiB Flash 和 8 KiB SRAM。启动代码只支持栈上状态。check.py 加载 ELF，检查初始栈指针和 Thumb 入口，从复位入口执行，在 BKPT 读取 r0。每个十六进制位记录一个事件，1 为采样，2 为干，3 为湿，4 为采样结束。预期 0x124134。首次构建 .vectors 8 字节，.text 含只读数据 4156 字节，未测峰值栈使用量。

仅供指令模拟，固件用断点结束。尚未接入真实传感器、SysTick、UART、异常上下文切换、内存分配器或线程模型。要验证异步抢占，下一步应加入中断向量和上下文保存恢复，在读数任务运行中注入高优先级事件，记录中断到告警启动的延迟及恢复后的执行位置。
