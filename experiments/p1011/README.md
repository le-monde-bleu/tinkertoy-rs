# P10.11　启动宏、运行时信任边界与资源对照

P10.10 工作区为基准。[反向差量](before.patch)只在临时副本应用。对照 [P10.10 记录](../p1010/after.json)验证 24 个核心输入的 SHA-256。前后系统配方、应用、调度和服务源码保持一致。

## 方法和边界

参考 Asterinas（USENIX ATC 2025，§6.2.1，Table 9）自行实现两步估算。没有用作者的原始统计程序校准。此口径不能代替健全性证明。

1. [audit.py](audit.py) 对两个目标各自检查工作区 8 个库和 8 个系统二进制，启用 boot，读取 Cargo 正常依赖图。二进制单独建节点，保守纳入包内库和包级直接依赖。排除编译器自带库、测试和构建脚本。用同一 rustc 的展开输出扫描 unsafe、内联和全局汇编、导出及节属性。命中的整个 crate 及其依赖闭包计入 TCB。只在检查展开时使用 RUSTC_BOOTSTRAP=1 和 -Zunpretty=expanded，实际构建清除该变量。工具针对本工作区的路径、目标和配置，不接受未知第三方包。文本扫描可能误报，不能替代通用语义审计。
2. 三个应用用 Rust 1.82.0、release、LTO、单代码生成单元及调试信息同时生成 LLVM IR 与 ELF。以带有效调试位置的 IR 指令为样本，沿 scope 解析源文件，同一镜像按规范路径和非零行号去重，排除调试伪指令、工具链库、无定位指令。按源码所属 crate 分摊，通用底座的单态化代码仍归底座。链接器最后消除的指令与 IR 可能不同。独立汇编、链接布局及编译期宏不按汇编指令逐行计入 LCS。
3. 旧版 8 个二进制展开均命中，新版上层 15 个 crate 每目标均为零。旧版的 100% 来自把外部宏展开产生的 unsafe 归于使用者。若按宏定义归属，旧底座自身为 60–65 LCS。新底座自身为 57–71 LCS。变化主要是调用方退出保守闭包。代码安全还需信任硬件、底座的安全接口、栈空间假设和初始化顺序。
4. [verify.py](verify.py) 可离线检查归档。原始结果见 [旧 LCS](lcs-before.json)、[新 LCS](lcs-after.json)、[旧资源](before.json)、[新资源](after.json)。统计工具仅用于实验。

## 三个应用的 TCB 与开销

旧 TCB 等于旧总 LCS。新 TCB 均只有 tt-startup。尺寸单位 B，ARM 计有内容的分配节，IA-32 计 PT_LOAD 文件长度之和，BSS 为独立列，目标间不可横向相减。应用数据来自同组选项下带调试信息的 release 构建，不含非加载调试节。静态任务栈区均不变。

|平台与应用|旧 TCB / 总行|新 TCB / 总行|新占比|代码或加载文件量|BSS|
|---|---:|---:|---:|---:|---:|
|ARM Monitor|142 / 142|60 / 141|42.6%|2440 → 2358|88 → 80|
|ARM Actuator|136 / 136|69 / 147|46.9%|2412 → 2330|72 → 64|
|ARM Gateway|169 / 169|71 / 177|40.1%|3884 → 3896|232 → 232|
|IA-32 Monitor|139 / 139|57 / 137|41.6%|4250 → 3905|22728 → 22720|
|IA-32 Actuator|134 / 134|67 / 145|46.2%|4221 → 3948|22712 → 22704|
|IA-32 Gateway|170 / 170|70 / 179|39.1%|5892 → 5972|35156 → 35156|

独立的普通 release 配对构建复用 P10.10 的无标记镜像量测。ARM / IA-32 的类型化下游任务服务为 4012 → 3916 / 5759 → 5539，双任务通知为 6320 → 6328 / 12167 → 12183，时钟为 1316 → 1124 / 2219 → 2235。任务服务状态 148 → 140，两端时钟保持 4 B，通知保持 72 B。没有新增静态栈预留。未量测动态高水位与时延，不将所有变化归因于单条指令。

核心有效行 3016 → 3037，底座 951 → 972（含 23 行构建脚本，不含链接脚本）。单平台运行时底座 ARM 604 → 617，IA-32 712 → 728，独立汇编分别 47 → 52、144 → 152。unsafe 关键字命中行 46 → 43，汇编宏 11 → 12，函数 282 → 281，分支 140 → 142，短路 88 → 89，循环 18、公开 trait 36 不变。均为词法计数。

## 验收

- [主机 44 项](host.txt)、[底座 Miri 5 项](miri.txt)、[依赖检查](dependencies.txt)、[旧约束回归](constraints.json) ARM 24 项和 IA-32 6 项通过。Miri 仅运行可解释的窗口与槽模型。
- [两端入口负例](reject.txt)均拒绝访问私有 Machine、非法绑定深度和重复安装不同策略。诊断不承诺识别每个恶意构建输入。
- [启动和寄存器](p2.json)、[服务与时钟](p7.json)、[线程和嵌套事件](p8.json)、[应用回放](uart.json)共 18 组通过。业务字节与 P10.8 已核验轨迹一致，栈通告按新 ELF 独立检查。下游 field 两端通过。[诊断镜像](prune.json)两端各五种配置、六条路径结果与 P10.10 一致。三个应用的 ELF 还检查了入口存在、绑定函数及 INSTALL 不驻留、状态与栈分离及对齐。
- 编译器必须保留 used 引用触发的单态化，并正确处理汇编别名和节指令。当前只验证两种 ELF 目标、既有配置和指定工具链。不能推断所有构件或编译选项都安全。

## 复现

在本版本工作树根目录使用既有 P10.10 工具和同级 tinkertoy-rs-open 下的模拟器、pyelftools。保留 Git 历史用于约束旧对照。PowerShell 7 下运行，按顺序生成归档。仅查看已保存数据可单独执行最后一行。

```powershell
$env:PYTHONUTF8='1'
$env:CARGO_INCREMENTAL='0'
$deps=(Resolve-Path ../tinkertoy-rs-open/target).Path
$q='experiments/p1011'
cargo fmt --all --check
cargo clippy --workspace --all-targets --frozen --no-deps
cargo test --workspace --lib --tests --frozen > "$q/host.txt"
cargo +nightly-2025-02-01 miri test --frozen -p tt-startup --lib > "$q/miri.txt"
python -B experiments/p1010/check.py > "$q/dependencies.txt"
python -B experiments/p96/check.py > "$q/constraints.json"
python -B experiments/p1011/reject.py > "$q/reject.txt"
foreach ($p in 'p2','p7','p8') { node "experiments/$p/check.mjs" "$deps" > "$q/$p.json" }
$env:P9_ONLY='arm,pc,p9,gateway,monitor,actuator'
node experiments/p9/check.mjs "$deps" > "$q/uart.json"
python -B experiments/p108/check.py experiments/p1011
$env:CHECK_TRIM='1'
python -B experiments/p1010/measure.py --p1011
python -B experiments/p1011/audit.py
python -B experiments/p1011/verify.py
```
