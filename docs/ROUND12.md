# 第十二轮 · 组件裁剪、动态策略、任务生命周期和内存管理

2026-12-18。基线为[第十一轮 0bbcd2d](https://github.com/le-monde-bleu/tinkertoy-rs/commit/0bbcd2d)。原版各仓库版本由 [reference.py](../tools/reference.py) 固定。以下区分未修改的 C++、测试时修正的副本和 Rust 独立实验。目录 results/2026-12-18-round12/ 保留本轮快照，第十一轮数据不覆盖。

## 1. 未绑定的组件还占用多少存储

[Multi](../components/scheduler/src/scheduler.rs) 原来每槽保留状态、优先级和剩余时间片。现在按字段分数组，with_storage 可把后两个字段的类型分别换成 ()，时间片配置也随之消失。默认仍为 usize 和 u16。无优先级只允许一层，无时间片时 remaining 返回 None，旧动态事件入口忽略 Tick。[类型装配入口](../components/scheduler/src/scheduler/assembly.rs)拒绝在无时间片时绑定 Countdown。

[ARM 对象布局](../results/2026-12-18-round12/layout.csv)按字节计。四槽单层 FIFO 完整 88，去时间片 76，去优先级 72，两者都去掉 60，节省 28 字节（31.8%）。四槽四层默认 Multi 从上一轮 140 降到 136，装配器包装后仍是 136。单独编译创建路径时，直接调用、最小装配、额外绑定未调用处理器的[机器码](../results/2026-12-18-round12/flash.csv)均为 478 字节且哈希相同。该结论限于这条路径。

[24 种调度组合](../results/2026-12-18-round12/matrix.csv)与 C++ 的 288 个任务选择点、96 个时间片余额一致。[约束实验](../results/2026-12-18-round12/constraints.csv)两端各接受一个合法配置，C++ 拒绝 2 个，Rust 拒绝 8 个，其中新增无时间片绑定倒计时、无优先级配置多层。另复查[24 项边界观察](../results/2026-12-18-round12/cases.csv)。

## 2. 任务属性和生命周期

[控制器](../components/task/src/controller.rs)允许组合 Fields、State、Packed 和自定义属性。四种 ARM 控制块从单独栈指针、增加 u32 标识、再增加 u32 优先级到加入状态，两端依次为 4、8、12、16 字节。将标识、优先级、状态各压入 4、2、2 位后，两端均为 8 字节，含对齐，不含栈内容。压缩形式要求标识小于 16、优先级小于 4。控制器接口仍使用 u8。

create_initialized 让初始化函数访问已分配的栈信息和属性，失败时回收。set_priority 支持运行期变更。需要镜像状态的配置在事件后遍历任务槽同步属性，代价为 O(N)，未选择时跳过。[单元场景](../tests/round12.rs)覆盖重用、优先级调整、状态迁移、初始化失败和析构次数。

[原版探针](../tools/round12/reference.cpp)调用 TaskInitializerBuilderWithArgs、AssignUniqueIdentifier、AssignPriority、StateSupport 和 Scheduler::Assembler。[Rust 探针](../tools/round12/probe.rs)使用控制器和 Fixed 分配器。连续六轮创建、阻塞、唤醒、结束均得到 1312、0323、1312、0320。四位依次表示选中任务、子任务优先级、父状态、子状态，状态 0 至 3 分别为空、就绪、运行、阻塞。C++ 重用静态任务，探针按事件手动写入状态并适配非 const 访问器。因此这里验证了调度选择和属性读写，不能据此断言两端自动回收及状态同步路径相同。

## 3. 裸机动态策略

原版 Virtual::StlMapImp 与 Rust 保留空层的 Sparse 分别在第 1 层使用 FIFO、第 3 层按标识降序。两轮出队均为 3、2、0、1。共创建两个策略，离开作用域才销毁两个。[对照记录](../results/2026-12-18-round12/paired.json)也保留另一条路径的诊断。原版 Normal::StlMapImp 析构时把 destroy 调用写成依赖类型，本轮 GCC 实例化失败，作为独立反例。

Rust 另支持立即释放空层。初测发现删除最后一个元素后 BTreeMap 仍占 144 字节，现于最后一层移除时重建空映射。replace_policy 是 Rust 扩展，拒绝不存在的层和带外来任务的新策略。裸机测试让任务 0 运行，任务 1、2、3 等待，将同层 FIFO 改为降序，验证旧策略清空、后续依次运行 3、2、1 并最终为空。

[板级堆](../examples/board/arena.rs)在启用 alloc 的固件中提供 GlobalAlloc 和 kmalloc/kfree，预留 1024 字节、20 个记录槽，按 8 字节对齐。单核 Cortex-M3 用 PRIMASK 保护操作，不支持 NMI 或 HardFault 重入。显式申请覆盖耗尽返回空指针和释放后恢复，Box 和映射内部的不可失败分配遇到 OOM 仍可能终止。该堆与下节的 Buddy 算法对照分开测试。

## 4. Buddy 的两个独立问题

- [Rust 分配器](../components/memory/src/memory.rs)原先优先向低地址递归，可能拆开较大的空闲块。256 字节池依次申请 64、16，释放首块，再申请 16，原先返回偏移 0，原版返回 80。现在按可用块大小再按地址选择，代价是扫描可见节点。FreeList 增加按偏移释放的适配入口。
- 未修改的 C++ BinaryBuddyAllocator<4,16> 通过内核服务宏导出的 kmalloc 连续请求 128、128、64，返回偏移 0、128、128。第三次覆盖仍在使用的第二块。getFreeBlockOfOrder 跳过父块已被占用的候选后，区间耗尽仍可能返回旧索引。只清除旧索引又会漏掉可拆分的大块，出现尚余 128 字节却拒绝 15 字节的情况。
- [对照脚本](../tools/round12/compare.py)只在 target/round12/fixed 生成临时头文件，从实际命中索引推进，区间耗尽则向更高阶申请并拆分。原版头文件哈希和替换文本见 paired.json。修正副本与 Rust 均返回 0、128、-1。未改动作者仓库，也未让 Rust 模仿重叠分配。

[碎片序列](../results/2026-12-18-round12/buddy.csv)使用种子 12，含定向样例和 32 轮随机操作。与修正副本逐项一致的 1340 条命令包括 670 次申请（411 成功、259 拒绝）以及 670 条释放命令（411 次实际释放、259 次空槽跳过）。脚本另检查对齐、边界、不重叠、拒绝时确无可用连续对齐块以及每轮整池恢复。未修改的 C++ 只用于最小失败样例和前述生命周期、策略对照。

## 5. 整机资源开销

[六种固件及 RAM 快照](../results/2026-12-18-round12/arm.json)来自 QEMU LM3S811EVB，thumbv7m-none-eabi release。[生命周期示例](../examples/lifecycle.rs)每种输出六次 start parent resume exit 后输出 PASS。单层组父子均为优先级 0，创建后显式让出。各镜像还运行独立的队列检查，动态组额外运行策略替换、堆耗尽及统计逻辑。

| 配置 | Flash（B） | 静态 RAM（B） | 内核栈水位（B） | 两个用户栈水位（B） |
|---|---:|---:|---:|---:|
| full 多级 | 13105 | 256 | 880 | 120 / 136 |
| trim 多级无时间片 | 13073 | 248 | 856 | 120 / 136 |
| fifo 单层无时间片 | 13217 | 184 | 612 | 120 / 136 |
| flat 单层再去优先级 | 13193 | 168 | 580 | 120 / 136 |
| dynamic 动态多级即回收 | 23602 | 1452 | 852 | 128 / 136 |
| retained 动态多级保留空层 | 23610 | 1452 | 836 | 128 / 136 |

Flash 包含初始化数据。静态 RAM 为 data 与 bss，含动态组堆和统计，不含另留的 4160 字节任务栈区和 2048 字节 MSP。动态组在 8 KiB SRAM 内仅余 528 字节间隔。水位按 0xA5 填充测得，包括启动，不可与第六轮执行跟踪的活动栈直接比较。

同组比较，full 到 trim 减少 32 字节 Flash 和 8 字节静态 RAM，fifo 到 flat 分别减少 24 和 16 字节。跨组切换调度方式还会改变执行路径，不能把整机差额都归于字段裁剪。dynamic 相比 trim 多 10529 字节 Flash、1204 字节静态 RAM，包含测试逻辑。未测同构 C++ 整机差额或延迟。

堆记录依次为在用、峰值、申请数、释放数、失败数。峰值按对齐后载荷计，已包含在预留池内。独立 swap 阶段即回收组 8 次申请和释放，保留组各 5 次，两者峰值 208 字节、结束归零。重置后检查多层队列，清空时两组分别占 0 和 208 字节，销毁后均归零。扣除该检查的 5 次申请和释放，六轮生命周期中即回收组申请和释放各 48 次，保留组申请 5 次、释放 0 次，末尾仍持有 208 字节。两种方式均无意外分配失败。

## 6. 复查

沿用[第十一轮准备步骤](ASSEMBLY.md)取得 target/ref 和工具链。在仓库根目录执行以下命令，默认对照已存结果。arm.py 去掉 --offline 可重新构建并运行 QEMU。生成新快照时才用 --write。

```text
cargo test
cargo test --all-features
python tools/audit/run.py --host
python tools/assembly/run.py
python tools/round12/compare.py
python tools/round12/arm.py --offline
```

[验证记录](../results/2026-12-18-round12/validation.txt)含默认 37、全功能 39 项集成测试，各另有 1 项文档测试，以及格式、Clippy、ARM、IA-32 v86 回归。[三应用串口实验](../results/2026-12-18-round12/live.json)沿用 C++ 串口修正副本。按[第九轮模块口径](../results/2026-12-18-round12/modules.csv)，Rust 调度、执行、内存和模块入口共 2318 行，加打印和板级代码共 3328 行，计入板级堆。动态策略的裸机结论限于上述 ARM 模拟板，未覆盖 IA-32 动态堆、真机或 FastModel。
