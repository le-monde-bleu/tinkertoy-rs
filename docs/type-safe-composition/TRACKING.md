# 类型安全组装 · 开发追踪

[工程方案](P1-P20.md) · [十类 Module 覆盖清单](coverage.csv) · [安全不变量](INVARIANTS.md) · [基线记录](../../experiments/p1/baseline.json)

每阶段记录目标、代码入口、关键设计、放弃的方案及理由、对应的可证伪预期、实际验证和剩余风险。后续试验只追加关联用例或证据，不复制历史矩阵。

## P1　冻结基线与建立干净工程

分支 `research/type-safe-composition`。方案版本 [8af8b1e8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/8af8b1e840bd644ef50df28c62074d4bf69bed17)。冻结 [N30 b8a2b0b8](https://github.com/le-monde-bleu/tinkertoy-rs/commit/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92) 为迁移参照。归档内部的干净重建使用 N29 的 `8db54a30`。P10 才冻结新工程的功能基线 A，P1 空壳不能用于声称内核开销下降。

### 工程入口与设计取舍

1. **让 Cargo 从空的依赖图开始。** 根 [Cargo.toml](../../Cargo.toml) 改为虚拟工作区，去掉根 package 后旧 `src/lib.rs`、根 tests 和 examples 不再被 Cargo 自动发现。唯一依赖是 `tt-smoke → tt-modules`。旧源码保留作逐项迁移材料。依赖旧根包的历史应用请在 N30 独立检出构建。P2 再添加 foundation，不预建没有实现的 crate。
2. **把 N30 Gateway 的长度约定移到调用边界。** N30 的 `Gateway::handle` 接收 32 和 64 字节的数组，调用方检查返回长度。新 [Process<IN, OUT>](../../modules/src/services.rs) 保留该接口形状，用常量参数表达容量，去掉角色名。`invoke` 仅返回输出借用中的有效前缀，调用者无需重复切片检查。它不能防止提供者写错内容。只接受同步处理，不在 P1 引入通道、生命周期框架或全局注册表。
3. **用一个字节排除硬编码。** [smoke](../../systems/smoke/src/lib.rs) 选择 `Process<1,1>`。回显实现和故意报告长度 2 的实现共用同一调用点。这个例子验证静态接线和越界长度拒绝，不计入完整 Module 替换。
4. **用两种独立检查验证隔离。** `cargo metadata` 能发现新增包和依赖边，但看不出 `include!` 或相对路径读取旧源码。将两份根文件、两份包清单和三个 Rust 源文件复制到临时目录，使用新的 target、禁用增量、离线冻结构建，检验这七个文件足够。核验脚本在实验目录，Cargo 不调用 Python。
5. **避免抽象层堆叠。** [覆盖清单](coverage.csv) 顺序对应方案 §3.3 与 §7.4，列出最小接口、可换构件、需要公开的构建块、所有者、底座原语、正反例与裁剪对象。P4 先处理控制器固定的任务外形，P6 再处理具体分配器耦合。P2 和 P7 共用真实切换路径，禁止为三个跨层 Module 复制机器帧。

### 固定环境与可复核范围

- 宿主 Windows x86-64 MSVC，rustc 与 Cargo 1.82.0。release 固定 `opt-level="s"`、LTO、单代码生成单元与 `panic="abort"`。编译器完整版本、七项输入摘要、依赖图及 N30 文件哈希见 [baseline.json](../../experiments/p1/baseline.json)。
- 两个目标为 `thumbv7m-none-eabi` 和 `i686-unknown-linux-gnu`。P1 只产出 rlib。P2 链接参照固定提交中的 `assembly/link.rs` 和 `examples/n15/.cargo/config.toml`。ARM 用 `--cfg=tt_board_arm` 与 `-Tboard.ld`，IA-32 用 `--cfg=tt_board_ia32 -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld` 与 `-Tplatforms/ia32/link.ld`。迁移路径时保留参数语义。
- ARM LM3S811 的 QEMU 9.2.4 和 IA-32 的 v86 0.5.494 复用同级共享工具链。独立清点 `tinkertoy-toolchains` 下两个版本目录，逐项对照各自的 `.sha256.json`，分别 248 和 12 个文件匹配。[本机快照](../../experiments/p1/local-tools.json) 记录清单摘要和差异，属于一次性读数，不是运行库依赖。
- `tinkertoy-rs-open/target` 的 QEMU 主程序、SeaBIOS 和包锁匹配 N30。`trace/sp.dll` 摘要不同，`meter30/meter.dll` 缺失。未改动共享环境。两者只用于后续测量，测量前须按固定源码 `tools/trace_sp.rs`、`tools/n30/meter.py` 独立重建并校准，不能将当前插件当成原测量环境。P1 没有使用插件或模拟器。

### 验证与问题定位

|核对项|结果|
|---|---|
|固定 Git 对象及归档|外层 13 项、内层 1,339 项 SHA-256 通过。历史链接与工具链信息单列。未重跑 N30 负载|
|工作区|两个本地库、一条边、零外部包。锁文件和允许的构建输入已固定|
|隔离构建|两个目标分别通过 release 构建。主机一个测试覆盖正常与越界两条路径。格式检查通过|
|复核器|首次记录后复读发现目标元组与 JSON 数组类型不同。统一列表表示后按同一记录做精确比较|

|N30 统计口径|文件|代码行|函数|分支|循环|
|---|---:|---:|---:|---:|---:|
|框架|64|8,370|789|452|38|
|含应用与接线|87|9,262|847|526|47|
|可信底座 Rust 子集|5|840|77|48|5|

统计沿用 N20 文件集合、N21 增量和原始 `metrics`，逐项与 N30 的三组统计核对。底座子集有 45 行 unsafe 和 9 行汇编宏计数，不能当完整可信基。初次直接读取 Windows 工作树得到 8,436 行。原脚本按 LF 查找测试模块边界，CRLF 会多计 66 行。现在读取固定提交并统一源码行尾，二进制归档直接按原字节核验。

### 复核方法

在 P1 版本根目录执行。普通开发构建只需第一条命令。完整复核需要包含 N30 的 Git 历史、Python 3、Rust 1.82.0、宿主链接器及两个已安装的 Rust 目标。

```powershell
cargo build --workspace --frozen --release
cargo fmt --all -- --check
python -B experiments/p1/verify.py
```

[核验器](../../experiments/p1/verify.py) 复读固定归档和 P1 记录，构建目录自动释放。复核绑定 P1 的输入和宿主环境，后续阶段修改工作区后应从 P1 提交独立复核。无底座、上下文切换或异步资源实现变化，按方案不启动 Miri、整机回归、资源测量与历史组合矩阵。下一步 P2 接入可信机器底座并核验两端启动和陷阱往返。
