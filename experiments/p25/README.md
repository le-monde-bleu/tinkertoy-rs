# P25 运行检查与验收探针分离、Edge 镜像归因

基线 P24 2bb2135c9e3e8064f1a790f341790b5ee81f4450。对比 P23 9f2c465d1caba2955d925551ff6b18c5fa7cf9fd。两个问题分开测量。先保持指令路径上的业务操作、验收条件和串口输出相同，观察断言诊断与内联选择。再对比 P25 含探针及不含探针的两个发布镜像。

## 使用方式

~~~sh
cargo build --release --frozen -p tt-edge --features boot --target thumbv7m-none-eabi
cargo build --release --frozen -p tt-edge --features boot,acceptance --target thumbv7m-none-eabi
~~~

默认 boot 运行示例业务。第二条启用故障注入、固定样本预期和重复操作验证。两者都启用优化，均无需 Python 组装。其他可选系统为 tt-sampler、tt-lifecycle、tt-pipeline、tt-thermal。前四个涉及应用侧探针的系统（Edge、Sampler、Lifecycle、Pipeline）通过 Cargo feature 传递至对应应用。Thermal 只切换系统侧探针。不用 --all-features 来衡量正式版，按系统独立构建，避免 Cargo feature 合并。示例仍使用确定性输入，正式路径保留超时、背压、重试和告警等业务负载，未替换为物理传感器。

## 审查和取舍

[逐处清单](results/sites.csv) 扫描 apps、systems、foundation、modules、composition 下的 Rust 源码，列出显式 assert 系列、panic、unreachable、todo、unimplemented 宏调用处，包含测试目录。以源码位置计数，宏展开次数和机器执行次数另计。基于当前文件布局识别测试块与单项 cfg，并逐项核对。未穷举编译器插入的边界检查、所有 unwrap/expect、格式化路径或第三方库。

|位置|P24|P25|处置|
|---|---:|---:|---|
|机器层 / 构建脚本|7 / 2|7 / 2|栈布局、入口、嵌套及链接约束保持|
|组装与通用模块|5 / 27|5 / 27|保留服务号、容量、就绪集合、活动分配、写入发布与失败终止|
|单元和集成测试 / 独立 Smoke 与 Mixed|566 / 76|566 / 76|原已独立，不进入八个系统的常规运行入口|
|八应用及系统共用路径|89|59|保留请求、回执、状态转换、停写、最后访问、提交及失败处理|
|八应用及系统验收专用|0|30|按配置开放，含共享 alarm 的一处|

30 是新版本的源码位置数。部分断言拆开、合并，部分改由主机核对实际输出。不要按逐行迁移理解。尤其不能全局换成 debug_assert!，因为 assert!(w.reclaim(k) == Some(self.value)) 等表达式还承担实际操作。

- **Edge** 将过早确认、强行复用、固定序号、旧完成、错误客户、重复 ACK、伪回执和重复执行等探针隔离。正常写借用、取消、停写确认、提交拒收、重试、成功 ACK、严格递增的风扇键与回执匹配、退出时空闲检查仍执行。日志报告实际开关状态和最终 FREE，去掉硬编码序号和隔离数量。对照脚本只重写这两处旧标签，仍要求 OFF → 抢占 → ON → OFF → FREE 顺序。
- **Sampler** 保留两任务停写协议、实际背压、失败重试和单次交付。越权请求、迟到完成、错误停写、重复确认和固定电压预期进入验收版。App::retry 返回实际毫伏值。
- **Lifecycle** 旧成员重选、提前回收及第二次回收进入验收版。正式版仍执行机器提交回调、回收并核对返回的资源。run 返回最后的工作结果。
- **Pipeline** run 实际消费并返回 u32 和，验收版另查固定顺序、和及额外出队。两个 run 和 retry 的返回类型由单元值变为数值，普通分号调用兼容，依赖原函数签名的下游需要调整。三个系统复用 [decimal.rs](../../systems/shared/decimal.rs) 的有界十进制输出，避免把正确答案预先写到日志中。
- **Thermal** 以真实告警结果选择日志，保留非零键、抢占和回执检查，重复 TAKE 只在验收时执行。**Monitor、Actuator、Gateway** 无需新开关。Gateway 批量接收改布尔断言的[独立试验](results/gateway-boolean.json)反而增加 44 / 56 B，保留原比较断言，逐字及两种批量大小均回到 P24。

## Edge 归因

[22 次运行](results/edge.json) 与[摘要](results/ablation.csv)使用 P23、P24 的 Git 归档，临时修改后重建，原始输出完全相同。单位 B，前列为 ARM Flash，后列为 IA-32 可加载段的文件字节。

|实验|ARM|IA-32|
|---|---:|---:|
|P23 原始|12328|17594|
|P24 原始|12836|18106|
|P24 只改三元组比较|12277|17325|
|P24 只改 commit 的 Option 布尔值比较|11091|15686|
|P24 系统入口所有 assert_eq! 改布尔比较|8814|13045|
|P23 同样处理系统入口|9110|13261|
|P24 同时处理系统入口与共享 alarm|8902|13105|
|上一行再禁止应用 run 内联|8902|13105|
|P24 原始仅强制 run 内联|12808|18138|

1. P24 比 P23 多 508 / 512 B。在原始镜像中，按符号名合计 control 与 demo_edge 相关函数，2082 → 2476 / 3481 → 3913 B。这与控制流拆分有关系，但内联会改变符号归属，不能把差额都判给闭包。强制内联也没有两端一致的收益。
2. 比较断言在失败路径需要提供两侧的格式化值。保留相同求值和条件，换用布尔断言使 P24 系统入口方案减少 4022 / 5061 B。单改三元组与单改提交的收益不能相加，共享格式化实现及链接布局存在交互。调整两代相同位置后，P24 反而小 296 / 216 B。证据支持优先控制诊断开销，不能据此声称原 508 / 512 B 全由格式化引起。
3. P25 验收版仍运行探针，两端为 8898 / 13042 B。再关闭验收探针，两端减少 728 / 1136 B。与 P24 比较时还包含输出与控制流调整。禁止把省去的负向试验计为契约机制本身的提速或内存节约。布尔断言在失败时不再打印比较双方的值。

## 完整对照

[正式版](results/release.json) 与[验收版](results/acceptance.json)对照 [P24 归档](../p24/results/after.json)。[逐镜像明细](results/resources.csv) 包含静态状态、预留栈和池。未测活动栈水位、执行指令数或实时性。

|系统|ARM P24 → P25 正式 / 验收|IA-32 P24 → P25 正式 / 验收|
|---|---:|---:|
|Edge|12836 → 8170 / 8898|18106 → 11906 / 13042|
|Sampler|8744 → 6002 / 7337|12247 → 8895 / 10767|
|Lifecycle|6276 → 5278 / 5122|9631 → 7614 / 7854|
|Pipeline|3454 → 2285 / 2037|5193 → 3517 / 3521|
|Thermal|2726 → 2726 / 2814|4293 → 4213 / 4333|

Monitor、Actuator 和三种 Gateway 大小相同，不要求逐字节相同。两平台各 10 份正式镜像和 5 份验收镜像的 .data、.bss、状态区、预留栈和池大小均与对应基线一致。Edge 的 ARM .text 减 4666 B，IA-32 .text 减 5688 B，.rodata 减 512 B。ARM Pipeline、Lifecycle 的验收版反而更小，固定预期可使后续数字输出常量化，这是合理解释，未单独隔离优化器的变换。

[规模与复杂度](results/audit.json) 沿用 P24 的去重口径。八系统 941 → 992 行，八应用 348 → 379 行，框架 4402 行不变，合计 5691 → 5773 行。应用与系统控制流关键字 87 → 94，命名函数 112 → 113，类型别名 30 不变。源码同时统计两条配置路径，含新增 cfg、实际输出和共享数字打印，未把编译期裁剪折算成代码行下降。控制流计数不等于圈复杂度。

## 验证与复现

- [两平台替换及 Mixed](results/swaps.json) 14 项，包括队列、事件表、就绪队列、Split 和 Full。[展开和裁剪审查](results/boundary.json) 20 个正式镜像，敏感展开只见 tt-startup，非 Gateway 无 requests.rs 可达行，未检测到堆分配符号。这个检查不等于对任意第三方实现证明健全性。
- [独立应用](results/isolated.txt) 8 项，[主机](results/host.json) 77 项，[定向 Miri](results/miri.txt) 13 项。[替代输入](results/controls.txt) 用关闭调试断言的优化构建各跑 7 项。不同的合法数据在普通路径可用，在固定预期的验收版按预期被拒。两版均拒绝错误回执、缺失回执和重放。
- 在仓库根目录使用 P24 的双目标 Rust、nightly-2025-02-01 Miri、Node、QEMU、v86 与同级工具目录。默认全量命令如下。只复核归档可执行最后两条。比较需保留两个基线 Git 对象和 P24 实验记录。所有生成镜像在临时树内构建，退出清理。

~~~sh
python -B experiments/p25/edge.py
python -B experiments/p25/run.py
python -B experiments/p25/run.py gateway-boolean
python -B experiments/p25/controls.py
python -B experiments/p25/audit.py
python -B experiments/p25/verify.py
~~~
