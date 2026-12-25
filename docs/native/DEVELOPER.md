# 原生构件组装与下游开发

先阅读[验收范围](N7.md)。原生入口是系统包的 Cargo.toml、Rust 绑定和板级构建脚本。旧 system.toml 仅用于对照，不会驱动这些入口。当前没有插件动态加载。所有目标运行在单核、裸机 no_std 环境。

## 从 ARM 到 IA-32

安装实验使用的 rustc 1.82.0、thumbv7m-none-eabi 与 i686-unknown-linux-gnu 目标标准库及 rust-lld。使用 PowerShell，从仓库根目录执行。每次进入包目录以加载它的 .cargo/config.toml。目标三元组 i686-unknown-linux-gnu 在这里配合独立链接脚本和多重引导入口，不启动 Linux 进程。

```powershell
Push-Location systems/gateway
cargo build --frozen --release --target thumbv7m-none-eabi
cargo build --frozen --release --target i686-unknown-linux-gnu --features fmt
Pop-Location
Push-Location systems/thermal
cargo build --frozen --release --target thumbv7m-none-eabi
Pop-Location
```

产物在各自 target/<目标>/release/<角色>。运行验证使用已有 QEMU、串口和 IA-32 桥接工具，见 [N7](N7.md)。实验脚本和旧 SDK 需要 Python，以上命令不需要。

## 迁移对照

每行第一种选择是普通包默认值。配方参数与候选逐条见 [coverage.csv](../../results/native/n7/coverage.csv) 及 [N1 输入](../../results/native/n1/candidates.csv)。

| 包 systems/ | 原选择与原生写法 | 注意 |
|---|---|---|
| pipeline | sparse/circular/bitmap/Fixed/Scan，改用 dense、shift、slots、dynamic、multi 同名 feature | 五个位独立，例 `--features dense,shift,multi` |
| monitor | full，或 replace | 不允许 fixed，需换读处理器 |
| actuator | full，或 fixed、replace 二选一 | 两者冲突 |
| lifecycle | 旧 memory、scheduler、lifecycle 迁入 [lifecycle!](../../systems/lifecycle/src/system.rs) 的 memory、ready、events、task | 在独立配方副本改参数，sparse 另需 alloc 或 buddy-heap。仅 [checked-lifecycle](N6.md) 支持审查后省略 |
| sampler | Ring、Tagged、shared、双缓冲、slots。切换 shift、private、one-buffer、external。OneShot 对应 one-shot,single-peer，Draining 对应 draining,drain-peer | 无标签不能共享双缓冲。external 选既有 staging 后端 |
| edge | Ring、Tagged、双客户、preempt、slots。可换 shift、one-client、cooperative、external | 仍检查停写、归还、告警确认 |
| gateway | compact，或 fmt | fmt 转发到内核 fmt-http。两种格式化使用同一 32 B 输入与 64 B 输出接口 |
| thermal | urgent 固定绑定 tt-urgent，固定事件表 | 交接时高编号优先，不承诺正在执行的处理器被抢占 |

## 用独立 Cargo workspace 接入应用

从仓库根导出源码包及两个相邻的示例。目标目录必须全新、位于仓库外。分发者可直接交付该目录，使用者只需要 Cargo 和目标工具链。导出不复制历史生成代码、旧 system.toml、ELF 或 target。目录层次决定相对路径，不能单独移动一个子目录。

```powershell
$dir = Join-Path $HOME ('iot-' + [guid]::NewGuid().ToString('N'))
pwsh -NoProfile -File tools/n7/export.ps1 $dir
Push-Location "$dir/meter"
cargo build --frozen --release --target thumbv7m-none-eabi
cargo build --frozen --release --target thumbv7m-none-eabi --features queue
cargo build --frozen --release --target thumbv7m-none-eabi --features pool,full
cargo test --frozen -p meter-app --all-features
Pop-Location
Push-Location "$dir/alarm"
cargo build --frozen --release --target i686-unknown-linux-gnu
cargo test --frozen -p local-policy
Pop-Location
```

1. 保持 kit/ 不变。复制 meter/ 为同级新目录，在 provider/src/lib.rs 实现采样和判定。用 acquire() 返回两个 u8，evaluate([u8;2]) 返回一个 u8。例中先取消 99，等待旧转换结束，再获取 58 和 83。上穿 80 时设最高位，低位记录增幅，返回 0x99。输入是确定性测试值，接真实传感器需另行实现驱动。
2. [下游提供者](../../examples/n7/meter/provider/src/lib.rs) 声明 Buffer<T> 和 Store。替换类型别名即可接入同接口实现。选择 queue 后，Duo 同时接管 SingleFlight 中的 Reading 和暂存槽号。pool 隐含 queue，进一步换成 HighFirst。full 使 [stage](../../systems/field/stage.rs) 核对该两值窗口。应用获得有效样本后才执行 evaluate。更改包名时保留 Cargo 依赖别名 application，按需使用 cargo generate-lockfile --offline 更新下游锁文件。
3. 第二个示例复用 Thermal 业务。[alarm/provider](../../examples/n7/alarm/provider/src/lib.rs) 实现 FIFO，导出兼容类型名 Urgent，Cargo 依赖别名 urgent 绑定到 local-policy。80 和 125 两组输入先遥测后告警。如果业务要求告警优先，则该策略不满足要求。
4. 两个示例入口分别复用 Pipeline 和 Thermal 机器层，产物名为 pipeline、thermal。meter、event 为各包默认入口标记，保留默认 feature。应用及构件禁止 unsafe。现有入口只适合对应接口和任务模型。新增另一类端口仍需框架工作。

## 接口与审核

| 接口 | 实现义务 | 测试或诊断 |
|---|---|---|
| Queue<T: Copy> + Default | 初始空、两槽 FIFO、满时拒绝且内容不变、空取返回 None | 交错入队出队、拒绝后顺序、乱序负例 |
| Pool + Default | 活跃键不重复，范围 0..2，按键取回原字节一次，非法或重复取回返回 None | 槽别名、损坏及重复取回 |
| SingleFlight<Queue<Reading>> | 串行推进、取消后等旧转换结束，票据由状态域签发 | 私有字段 E0451。Queue 不能直接成为封闭 Transport，E0277 |
| Scheduler<4> | 0 为空闲，拒绝无效或重复事件，保留父栈指针和业务所需顺序 | 重复投递，连续 complete，两个阈值帧的顺序 |
| Gateway::handle | 先检查输入和输出界限，返回有效长度或 None | 两种格式化各核对三对请求和响应 |

prune 对未登记提供者报 unregistered provider。事件调度缺少对应资源契约，full 明确拒绝。Meter 的 full 是两值暂存检查，未取得 N6 Ready/Book 的配对证据。不能用 --no-default-features、手工 cfg 或编辑可信清单替代审核。缺 linker script 或 board flags 时检查工作目录和目标设置，勿自行覆盖 RUSTFLAGS。
