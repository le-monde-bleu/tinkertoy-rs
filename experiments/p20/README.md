# P20 干净重建与研究验收

**指定范围内通过工程验收。** 冻结输入 [P19 1a8a20fe](https://github.com/le-monde-bleu/tinkertoy-rs/commit/1a8a20fe1a6c091cdb0026d8d96f3a1e85ea7435)。本轮只增加验收工具、回执和文档。主结果是受限构造下的资源权限约束、动态恢复和可定位的复验范围。没有证明任意替换安全、通用方案比手写更快或算法首创性。

## 验收范围

从 [固定对象](results/source.json) 用 Git archive 导出完整产品工作区及所需夹具。每组从新建目录开始，项目 target 为空，关闭增量和 Cargo 网络，使用锁文件。共享已安装的工具链、Miri sysroot 与模拟器。未重新安装操作系统或下载历史构建缓存。仓库外应用在另一临时目录，使用独立 Cargo 根和 target，仅依赖导出树提供的接口、库和底座。

|证据|执行与判据|结果|
|---|---|---|
|[宿主](results/host.txt)、[Miri](results/miri.txt)|启用 tt-composition/machine，按测试名和通过数双向核对|71 / 70 通过。宿主额外执行 bounded_full，1/2 槽各 55/2989 状态，共 78429 条边，零不匹配|
|[构件约束](results/constraints.json)、[执行模型](results/p8.json)|P9.6 当前端 ARM 5 正 19 负，IA-32 2 正 4 负。P8 入口、阻塞、优先级与启动条件|均预期通过或拒绝。P4–P7 另核对属性、事件、内存和服务提供者，跨阶段有重叠，不累加|
|[权限入口](results/rights.json)|复用 P13–P18 正负例，按导入和代码去重，错误代码或诊断必须匹配|8 正 41 负。覆盖设备借用、完成、帧回执、通道、选择器、混合连接与 Lane|
|[两端底座和构件](results/machine.json)、[关日志启动](results/off.json)|普通启动、寄存器探针、服务与时钟、线程与事件、栈重用、混合系统开关日志|每端 9 条运行回执，关日志另有静态检查，同一镜像不重复算运行次数|
|[八配方](results/boards.json)|每端 Monitor、Actuator、批量 Gateway、Pipeline、Lifecycle、Sampler、Thermal、Edge，另测当前逐字 Gateway|两端各 9 次。浇水输入及归一化响应与归档一致，闭环依次关、告警、开、关，最终两槽归还，零隔离|
|[仓库外应用](results/field.json)、[路由](results/routes.json)|Air 应用替换 queue/basic/scan/local/pool/buddy 和 direct/table/hooks/compact，各端 10 种配置|20 次均 AIR OK。使用已有外部开发夹具和自定义扫描策略，未改框架，未做人类开发者易用性实验|
|[独立替换](results/replacement.json)|另在仓库外重跑 P18 客户、手工表、依赖表和故障试验。与历史记录比对非计时字段|5 个正常替换、5 个故障。覆盖 18 个失败用例对，删边后漏掉 pressure|
|[同能力对照](results/paired.json)、[等长路径](results/lengths.json)|还原配置、静态布局、实际交付和执行计数|Sampler 五方案，两端均只提交一次 3300。Auto 和 Manual 在同一目录下逐端加载字节相同|

早期一次全量 Miri 运行在穷举模型处主动停止。最终保留宿主完整模型，Miri 对其余测试解释执行，二者都包含实际资源操作。宿主统计输出跨行，旧解析器只匹配同一行的 ok，导致汇总漏计一项。已按测试名和各套件通过数复算。Miri 不执行裸机切换汇编，不能证明任意交错。

## 资源与性能复核

[第一阶段离线重放](../final/verify.py) 通过 9 镜像、9 串口流、6 份栈跟踪、20 次下游、2 替换和 2 拒绝、4000 样本。[P19 离线重放](../p19/audit.py) 通过 13 份跟踪和 6000 样本。两批历史数据不合并。ARM 八个主配方和五个 Sampler 对照的 ELF 分别与 P19 完全相同，沿用原始跟踪。此次只复算 Gateway 历史分布，不把重放当作新独立样本。

|对照|核对后的差异|解释|
|---|---|---|
|P10.16 逐字 → 当前批量保护|ARM Flash 3896 → 4220 B，.bss 232 → 280 B，联合活动栈 1000 → 1032 B，九帧 SVC 103 → 34|省 72 次 WORD，增加 3 次绑定。首读至末写中位数 4081 → 3020，减少 26.0%。宿主 RTT 无稳定收益|
|E1 → 当前批量保护|Flash +264 B，联合峰值 +8 B，首读至末写 2848 → 3020|相同批量传递下付出额外代价，主要在接收段。固定读者不支持取消，不能替代完整协议|
|当前逐字 → 当前批量|同目录 ARM 3884 → 4220 B，IA 文件 6100 → 6388 B|两种当前配置的业务回执一致。逐字版没有专用池，批量版有 108 B。当前逐字镜像不同于冻结版，未将历史指令数归给它|
|Sampler Full → Auto|Flash 9568 → 9552 B，管道 20 → 16 B，.bss 40 B、联合峰值 672 B 不变。ARM 4432 → 4439，IA 3056 → 3080|只有局部空间收益。撤回普遍提速和普遍降低静态 RAM 的主张|
|Auto 对集中式 / 局部手写|Flash 多 1012 / 872 B，联合活动峰值多 200 / 112 B。两对照 ARM 4429 / 3877，IA 3193 / 2612|集中式最小，局部手写计数最低。主函数栈帧解释峰值差，管理对象本身只差 52 / 8 B|

IA-32 初次重建的八个主配方相对 P19 文件量差 −8 至 +4 B。检查发现加载内容含绝对路径。按历史路径长度分别重建七个非 Sampler 配方和五个 Sampler 方案，文件量、内存量与分节大小全部复现，五个计数 3056/3080/3080/3193/2612 也逐项重复得到。路径仍含随机目录名，不能声称跨目录逐字节一致。IA-32 用 v86 两次串口换行之间的客体计数，ARM Sampler 用首末 SVC 之间的指令数，跨平台不能比绝对值。无实板周期或 IA-32 活动栈结论。

## 权限审计与结论

- **必要性有条件成立。** [P11](../p11/README.md) 的逐字读取原本已校验当前读者和范围。换成接受一字节即完成的合法提供者可以提前唤醒，说明接口缺少帧长语义。延迟错领来自扩展 E1 私有使用边界。Sticky 忽略移除和提前报告停写是受控反例。不能据此认定原版永久读者存在实际错领，或替换必然导致错误。
- **有效性限于已接入的资源关系。** [池](../../modules/src/services/pool.rs) 以私有构造、不可复制写权和按值完成限制操作顺序。[Full](../../modules/src/services/full.rs) 以槽域、代次、实际归还和通知占用区分取消与最后访问。丢失归还证据时拒绝复用，失去可用性优先于错误释放。[就绪成员](../../modules/src/scheduler/checked.rs) 保留实例表，候选由可替换策略提出。[工作栈](../../composition/src/machine/workers.rs) 等底座同步回执后才回收。只有使用这些受检入口才有相应保证。
- **构件选择和裁剪边界。** Inline Stage 借用不逃逸，Closed Session 持有待提交值，Endpoint 核对当前标签，Channel 处理真正外借。Direct 可用槽内证据，Split 必须保留独立归还。外部提供者不能自行声明免检。仅 Edge 和 Sampler 在这组主配方保留可识别的 16 B PIPE，Gateway 按批量开关保留池，混合系统关闭日志后消除 JOURNAL 和工作栈。时钟镜像排除通知与工作任务标记。符号和分节证据不能证明所有内联代码都被消除。
- **可信边界。** P10.16 后新增或改变的底座入口集中在 [lib.rs](../../foundation/common/lib.rs) 和 [port.rs](../../foundation/common/port.rs)。RX 和欢迎输出用作用域借用，FrameCommit 只观察初始化状态，切换和恢复地址仍由底座持有。P14 至本轮底座和 composition 无差异，沿用 [P14 统计](../p14/README.md) 的 1018 行、43 个 unsafe 计数和 12 个汇编计数。上层未增加 unsafe。通过静态容量与分配符号核对零堆路径。未证明任意 Safe Rust 策略均无法破坏底座，尤其不覆盖恶意设备、未受控 DMA、栈溢出或多核。
- **可支持的技术贡献。** 构造关系限制允许省略的证据，私有权限约束合法操作，动态状态核对异步最后访问和提交。更换构件时按受影响事实映射验证义务。相对全量 50 项减少到 30 项，人工表 29 项，依赖关系 44 条。没有证明优于直接表或节约人工工时。手写强对照也能满足该有限模型。研究价值在组合后的责任边界与可复核性，实验不能单独确立文献意义上的新颖性。

## 重放

沿用 [P19 环境](../p19/README.md)，额外需要 nightly-2025-02-01 和 Miri。仓库根目录运行，保留输入提交与历史对象，禁用 Python 优化模式。第一行重新生成 P20 回执，最后三行可单独重放。Python 和 Node 用于验收；产品通过 Cargo 构建。

```powershell
python -B experiments/p20/run.py
python -B experiments/final/verify.py
python -B experiments/p19/audit.py
python -B experiments/p20/audit.py
```

本轮分组执行 run.py，最后独立执行 audit.py。默认一次运行所有组，亦可传 host、boards、apps、external、clients、gates、paired、rights、lengths、supplement 分组重测。supplement 使用 boards 的回执。等长路径验收按本机用户目录长度设计，其他目录长度的环境需先配平。归档不包含 ELF、target 和临时仓库。
