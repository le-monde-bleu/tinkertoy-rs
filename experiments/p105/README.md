# P10.5　Gateway 开销归因

[工程方案](../../docs/type-safe-composition/P1-P20.md) · [追踪](../../docs/type-safe-composition/TRACKING.md) · [台账](../../docs/type-safe-composition/INVARIANTS.md)

P10 基线 A 固定为 `c8ce7c15be9cb3f2277af391fca32c7273d3540b`，本轮为 A 的单独优化对照。沿用 [P10 输入](../p10/results/inputs.json) 与[本轮差量](results/delta.json)。只改三个生产文件及一个测试文件。保持 Rust 1.82.0、release、LTO、原板级配置和原服务 ABI。两批在独立路径抽取 P10 固定输入，使用空项目缓存起步。IA-32 的 panic 位置带有源码路径，初测短路径得到 8205 B，换用与 P10 等长的路径后回到 8221 B。以下只比较等长路径。不同路径的 ELF 哈希仍可能不同。

## 实测

单位 B。ARM 按文件内可装载节计 Flash，Gateway 的 .data 为零，静态 RAM 列为 .bss，栈池 4160 和 MSP 2048 另计。IA-32 取 PT_LOAD 文件字节之和。启动峰值取首次进入任务之前的 MSP 最大深度，运行峰值取之后的内核活动栈，联合峰值按同时刻重放挂起帧和软件保存区。各行名称对应 [results](results) 子目录，各含双端 stats.json、ARM stack.json 及可重放的 stack.gz。

|配方|相对哪一行改变|Flash|IA 文件|静态 RAM|启动|运行|联合|
|---|---|---:|---:|---:|---:|---:|---:|
|baseline|P10 重建|5976|8221|272|400|160|1040|
|lean|baseline，保留三次比较，失败不格式化操作数|4620|6788|272|400|136|1000|
|single|lean，单级 FIFO，仍将空闲槽入队并在选中时让出|4448|6478|240|352|144|1032|
|idle|single，空闲后备和首次 START 接纳|4220|6124|240|344|120|984|
|narrow|idle，32 字节帧的进度用 u8|4220|6124|232|344|120|984|
|words|narrow，按字移入并按字取出，未采用|4244|6124|232|344|120|984|
|direct|narrow，接收端改直接匹配，未采用|4200|6080|232|344|120|984|
|buffer|narrow，帧数组常量求值|4020|6044|232|224|120|984|
|final|buffer，FIFO 空状态常量求值|3884|5884|232|104|120|984|
|linked|final，只将就绪存储换为 Linked 的单级实例|4040|6116|232|152|120|984|

每行都在 QEMU 与 v86 跑相同九帧分片输入，检查完整 486 B 输出及尾部无多发数据，输出摘要与 P10 一致。不是十种独立业务。差分取决于优化顺序和链接布局。两处未采用的分支均回到 narrow 后再比较。单级调度器单独改动时，联合峰值比 lean 增加 32 B，空闲后备同时改变了接纳时机，不能把两者合计的收益全部归给队列。

## 设计取舍

- 原版 Kernel-Gateway/Sources/ThreadScheduler.hpp 用协作 FIFO 和独立 idle 支持，getIdleTask 取槽 0。原版 ThreadDispatcher.hpp 以 kTranslators 保留阻塞顺序，ThreadControlBlock.hpp 保存调用方指针供中断写入。沿用 FIFO 和后备语义，保留 Rust 的私有帧与标量返回。四个真实机器槽均在启动时建帧。START 只接纳 1 到 SLOTS−1，工作线程永久存在，槽 1 的 Vacant 足以区分首次接纳与全阻塞。此处依赖单核串行分派，若允许销毁工作线程，需要重新设计接纳条件。
- [Run 与 Readers](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/lib.rs) 继续复用 Multi、RoundRobin 和 Create/Block/Wake。优先级及预算选 ()，空就绪集由 current 映射至 0，不向调度器伪造 Running。等待 FIFO 与就绪队列各自持有索引。仅在完整接收后唤醒。u8 计数范围 0–32，帧长扩大时重新检查。没有修改硬件层、引入全局堆、动态注册或新的 unsafe。
- [调用与接收端](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs) 保留检查和共同表。原复位式 panic 不输出断言操作数，改用 assert! 保留失败终止，避免将数字格式化代码拉入镜像。baseline 的 pad_integral、整数 Display 及两种十六进制格式化在 lean 的大函数清单中消失。单此步省 1356 B，占最终 ARM 节省量约 65%。direct 只省 20 B 且复制服务号映射，继续保留唯一的静态表。
- 每个工作线程的帧仍为 32 B。words 对照利用连续四次移位覆盖旧字，未能减小 Flash。原接口允许任意 u32，不能借用保留值传错误或跨中断保留上层裸指针。九帧轨迹有 1 次 START、12 次 RECEIVE、72 次 WORD、18 次分块发送，共 103 次 SVC。没有测得调用次数降低，也没有据此推断执行周期。
- [FIFO](../../modules/src/scheduler/assembly.rs) 的 const 块仅强制空值常量求值，每个调度器仍有独立可变存储。嵌套帧数组同理。ARM boot 反汇编中保存寄存器 36 B，局部栈 332 → 60 B，原三次 memcpy4 不再出现，清零调用再用 8 B，峰值 104 B。其他路径仍有 memcpy。整段写水位为 120 B，任务水位 96 + 3×264 B，不能将 104 B 当作整个生命周期的内核栈需求。

## 与既有版本的关系

[原始数据](../p10/results/report.json)中原样 C++ Flash 4272 B，修正 C++ 4264 B。P10.5 比修正版少 380 B，静态节 232 对 268 B，任务独立峰值之和 888 对 1208 B，联合峰值 984 对 1012 B。启动 104 对 88 B，运行内核 120 对 84 B，均仍高于修正版。两者的内核栈预留为 2048 对 1024 B，动态分配区域和栈布局不同，不能由静态节推断总 RAM 更低。IA-32 无同配置 C++ 参考，P10 → P10.5 加载内存 43429 → 41044 B，栈池 16384 B 不变。未做最坏栈深、时延和完整 TCB 证明。

沿 P10 scope.metrics，核心 2809 → 2814 行，系统接线 454 → 453 行，生产合计增加 4 行。核心函数 266、if/match 139、while/loop 17、短路 86、trait 32、宏 5 均不变。接线函数 45、分支 36、循环 7、短路 8 不变。两个直接涉及 Gateway 的接线文件合计 201 → 200 行，含共享 Input。可信底座仍为 951 行。实验脚本、测试、注释均不计入。

## 复核

从仓库根执行 `python -B experiments/p105/verify.py`，检查输入差量、P9.6 约束结果、宿主测试、镜像摘要并重放十条 SP 轨迹。P10 的原始校验程序应在 P10 提交执行。重测沿用 [P10 环境](../p10/README.md)，需要 P10 Git 对象和模拟器依赖。以下 PowerShell 命令使用两个未存在、等长的项目路径，输出会更新本轮记录。

```powershell
$env:PYTHONUTF8 = '1'
$env:CARGO_INCREMENTAL = '0'
python -B experiments/p105/run.py "$HOME/tt-p105-test" baseline lean single idle narrow words restore direct
python -B experiments/p105/run.py "$HOME/tt-p105-prod" buffer linked final
cargo test --workspace --lib --tests --frozen
python -B experiments/p96/check.py
cargo +nightly-2025-02-01 miri test --frozen -p tt-irrigation --test roles
```

后三条的标准输出依次对应 host.txt、probes.json、miri.txt。宿主 34 项、角色 Miri 4 项通过。新用例遍历所有帧前缀长度、满值载荷、重复启动、已有运行者时的唤醒和复用顺序。P9.6 的两端正负对照与 P10 一致。按影响范围复用 P10 其他配方证据，未重跑无关应用和 C++。
