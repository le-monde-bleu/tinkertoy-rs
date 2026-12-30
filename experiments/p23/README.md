# P23 可复用请求控制器、分派适配与事件服务

基线为 [2c21c037](https://github.com/le-monde-bleu/tinkertoy-rs/tree/2c21c037f215369eeb0142276b185beb8dc5597b)，包含 P22 后的 Gateway 借用交付。应用、协议、可信机器底座和池协议均未改。沿用[表 VI 审查](../p22-cost/README.md)的职责和逐行差分规则。上一次审查基于 c6d4740e，借用交付改变了客户端和文件行号，复算两版内核侧总量及增量一致。

## 改动与使用方式

- [Requests](../../modules/src/services/requests.rs) 复用 Gateway 的固定帧接收路径。槽数 L、永久读者 R、帧长 N 在构造时检查 L=R+1，R>0，N 为 1–255。继续用一个 u8 保存进度。逐字读另要求 N 是 4 的倍数。计数、发布与唤醒顺序由控制器掌握，Sink 只接收字节和发布。请求处理不依赖具体调度实现，只要求 Schedule、Create、Block、Wake 及队列容量约束。池授予将 R 和 N 直接传给 Pool 的类型参数。自定义实现仍需遵守 FIFO、调度状态和发布语义。
- [调度配方](../../systems/gateway/src/lib.rs) 明确选择 3 个读者、32 B、两个独立队列及调度策略。原 Controller 别名保留。控制器移到外部 crate 后，Rust 孤儿规则不允许系统包在其类型别名上实现标准 Default。使用 `tt_gateway::readers::<[u8; 32]>()` 代替 `Readers::default()`，池模式由返回类型推断。没有再造一层转发包装。自定义调度器仍可用 Controller::new 直接注入。
- [Gateway](../../systems/gateway/src/main.rs) 的表绑定 start_service、slot_service、block_service 或 grant_service 和 word_service。[dispatch_rx](../../composition/src/machine.rs) 复用 Table 的真实 caller 和拒绝语义，只有 RX 或配方指定且返回 0 的 START、RECEIVE 才继续读串口。WORD 返回 0 也是数据。配方保留运行槽一致性断言及服务号选择。Gateway 的 boot 特性新增 tt-composition/machine 依赖，未引入外部包。
- [周期投递](../../modules/src/execution.rs) 在 Events 上复用 post，忙时跳过这一周期，计数由调用方持有。finish_event 消耗 complete 的结果，先取已排队的同级处理器，无候选时才惰性执行一次回调。Monitor 不补读，Actuator 补读 UART 并复用退出帧。设备协议、授权条件、事件绑定和业务状态继续由系统定义。没有引入第二套事件状态表。

## 独立与增量工作量

[逐行记录](results/lines.csv)按版本、文件、职责和接收路径标注。[统计结果](results/cost.json)包含哈希、配方成本和增删。统计宏展开前的实质源行，排除应用、客户端、通用构件实现、导入和纯分隔符。每节点独立计共享适配 19 行，Actuator 包含 Gate 5 行。单路径按 common 加对应路径投影，保留类型选择，剔除另一条路径及条件标记。借用和复制的差异在客户端。原版一列引用上轮未打补丁的本地 C++ 重计值，未重复运行 C++ 实验。

|独立交付|C++ 重计|P22|P23|相对 P22 减少|
|---|---:|---:|---:|---:|
|Monitor|135|65|61|4|
|Actuator|144|70|66|4|
|Gateway 批量|135|124|53|71|
|Gateway 逐字|135|129|52|77|
|Gateway 全路径维护|无对应配置|160|65|95|
|三节点，批量|414|259|180|79（30.5%）|
|三节点，全路径|—|295|192|103（34.9%）|

|以已有系统为起点|P22 新增 / 删除|P23 新增 / 删除|
|---|---:|---:|
|Monitor → Actuator|35 / 30|31 / 26|
|Monitor → Gateway 批量|122 / 63|51 / 59|
|Monitor → Gateway 逐字|127 / 63|50 / 59|
|Monitor → Gateway 全路径|158 / 63|63 / 59|
|逐字 → 批量|18 / 23|5 / 4|
|逐字 → 全路径|31 / 0|13 / 0|

同名对应文件按职责及文本求最长公共子序列，改一行算一删一增。复制 Monitor 修改为 Actuator 时，两版均直接共享 19 行、副本保留 16 行。若只取现成共享文件而从空白入口编写，P23 的 Monitor、Actuator 分别需要 42、47 行。结果是可复现的改写量估计，不能代替人工开发工时。固定帧、固定读者的 Gateway 获益最大，泛化结论不延伸至任意异步设备。

## 规模和复杂度

沿用 P22 去空行和整行注释的源行口径，含独立括号。框架统计 foundation、modules/src、composition/src 的 Rust 与汇编，排除 link.rs 和独立测试。系统按八个工程及其共享源码去重，不含应用业务、实验工具和 Cargo 清单。入口为系统侧子集。控制关键词是 if、while、match、loop 和行首 for 的次数，不是圈复杂度。

|范围|源行 前→后|控制关键词 前→后|函数 前→后|
|---|---:|---:|---:|
|八个入口|691 → 645|46 → 37|44 → 39|
|系统侧|1107 → 955|77 → 61|89 → 70|
|通用框架|4193 → 4402|232 → 248|393 → 416|
|合计|5300 → 5357|309 → 309|482 → 486|
|其中可信底座|1052 → 1052|48 → 48|70 → 70|

系统少 152 行，框架多 209 行，合计多 57 行（1.1%）。通用控制器承担了原先留在节点中的协议及额外形状、身份检查。合计控制关键词没变，类型别名 57 → 58。开发者少写与库维护者多维护同时成立。Gateway 清单增加一条可选依赖并更新 boot。

## 两平台资源与行为

[此前](results/before.json)和[此后](results/after.json)都是独立临时工作区 release 构建。rustc 1.82.0，ARM QEMU LM3S811EVB、IA-32 v86。ARM Flash 为可分配且有内容的节之和，IA-32 为 PT_LOAD 文件字节数。表内均为 B。ARM RAM 单列 .data+.bss 与 .stacks。IA-32 的 .bss 已含任务栈和引导区，不再叠加任务栈。

|镜像|ARM Flash|ARM RAM + 栈（不变）|IA-32 文件|IA-32 .data+.bss（不变）|
|---|---:|---:|---:|---:|
|Monitor|2194 → 2178|80 + 1040|3849 → 3833|22780|
|Actuator|2074 → 2052|64 + 1040|3925 → 3813|22764|
|Gateway 逐字|4066 → 4078|232 + 4160|6043 → 5983|35216|
|Gateway 批量借用|4584 → 4600|280 + 4160|6715 → 6707|35264|
|Gateway 批量复制|4658 → 4674|280 + 4160|6663 → 6639|35264|

分片、请求和归一化串口输出逐项相同，所有配对的 tt_state、栈预留和池符号大小相同。ARM 的差额在 .text，Gateway 增加 12–16 B，包含服务入口的额外检查，未按单条指令归因。IA-32 装载段间填充可变化，固定节大小不代表整个 PT_LOAD 内存跨度不变。本轮未重新测活动栈或时延。

## 证据和复现

- [77 项宿主测试](results/host.json)、[13 项定向 Miri](results/miri.txt) 包含[新增测试](../../composition/tests/receiving.rs)。两读者三字节帧与真实 Gateway 配置不同，覆盖错调用者、错代次、分片未完成、一次消费。额外检查未知服务、禁止补读、忙时跳过和完成优先级。
- [10 次替换](results/swaps.json) 在两平台分别用稀疏注册表替换两个事件应用的注册表，独立替换 Gateway 就绪队列、等待队列、调度器。[3 个编译反例](results/reject.json) 包括等待队列过小、缺少 Wake 和零读者。只修改临时副本。
- [展开与可达行审计](results/boundary.json) 的敏感命中仅在 tt-startup。事件镜像无 requests.rs 可达行，逐字镜像无 pool.rs 可达行和池符号，批量池 108 B。检查启动符号且无堆分配符号。可达行和符号检查不构成完整健全性证明。
- 从仓库根目录运行以下命令。第一条离线检查已归档结果及当前配方。其余命令重算成本、验证依赖并重跑实验，需要固定 Git 对象和原有同级 N30 工具目录、Node、Rust 双目标与 nightly-2025-02-01 Miri。脚本退出时清理临时构建和替换源码。单跑可给 run.py 传 before、after、tests、boundary 或 swaps。

```sh
python -B experiments/p23/verify.py
python -B experiments/p23/cost.py
python -B experiments/p1010/check.py
python -B experiments/p23/run.py
```
