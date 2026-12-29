# P9.5　单向依赖与架构中立性对照

[基线](before.json)取自 48a3d412，[当前](after.json)使用相同 rustc 1.82.0、release、链接布局和特性。两端各八个配方。五个 smoke 使用 probe，三个灌溉应用使用 boot。P2 额外运行普通版，未混入指标。按 [P9 方法](../p9/README.md) 复用历史输入与输出，本轮只跑本分支。回执中 p9 是沿用脚本的本地镜像标签。

## 源码

|范围|Rust 有效行|控制流代理|公开 trait|
|---|---|---|---|
|底座|879 → 751|134 → 106|3 → 3|
|框架含底座|2713 → 2586|339 → 311|32 → 32|
|两个系统工程|863 → 909|130 → 131|0 → 0|
|框架加系统|3576 → 3495|469 → 442|32 → 32|

[测量脚本](measure.py)只读 foundation、modules、composition 及两系统 src 的 Rust 文件，含底座链接辅助代码，排除 tests 目录和文件中首个独立 cfg(test) 标记起的尾部。去除行注释及空行。代理计 if、match、while、loop、for 循环、箭头和逻辑运算符的文本出现次数，可能含宏及闭包，不能视为圈复杂度。框架 unsafe 词数 48 → 47，系统 0 → 0，未展开宏。应用、汇编、脚本及历史代码不计入此范围。

## 资源

单位 B。按 ELF32 节表，镜像为带 ALLOC 且非 NOBITS 的节大小和，可写为 ALLOC 且 WRITE 的节大小和。初始化数据可在两列出现。含静态任务栈，ARM 另留 2048 B MSP，未计入表中。忽略节间空洞。IA-32 为装载内容口径，不能解释为物理 Flash。未测活动栈峰值、执行周期或真实硬件时延。

|目标|配方|镜像 P9 → P9.5|变化|可写 P9 → P9.5|
|---|---|---:|---:|---:|
|thumbv7m|p2|1791 → 1783|-8|1048 → 1048|
|thumbv7m|p7|6436 → 6320|-116|2152 → 2152|
|thumbv7m|clock|1344 → 1316|-28|1048 → 1048|
|thumbv7m|threads|8724 → 8536|-188|5376 → 5368|
|thumbv7m|events|6025 → 6017|-8|2112 → 2112|
|thumbv7m|monitor|3336 → 3312|-24|1128 → 1128|
|thumbv7m|actuator|3328 → 3314|-14|1112 → 1112|
|thumbv7m|gateway|6080 → 5984|-96|4432 → 4432|
|i686|p2|2720 → 2720|0|22708 → 22708|
|i686|p7|12315 → 12315|0|26868 → 26868|
|i686|clock|2219 → 2219|0|22704 → 22704|
|i686|threads|11497 → 11409|-88|23832 → 23824|
|i686|events|7756 → 7756|0|20700 → 20700|
|i686|monitor|8722 → 8722|0|22788 → 22788|
|i686|actuator|8805 → 8805|0|22772 → 22772|
|i686|gateway|8389 → 8389|0|35256 → 35256|

旧邮箱在 P9 直接模式已能被优化掉。只精简接口时三个灌溉应用大小持平，去掉 ARM 特殊解码后才有缩减。九线程的可写节减少 8 B，与移除保存基址的 Option 一致。[开发追踪](../../docs/type-safe-composition/TRACKING.md)记录中间对照。

## 验证与复核

[启动及依赖](p2.json)、[跨任务及时钟](p7.json)、[线程与事件](p8.json)、[灌溉应用](p9.json)共 18 条。归档用 `python -B experiments/p95/audit.py` 检查历史串口输出、分片轨迹和 16 个 ELF 身份。P9 应用比较时只归零两种问候中的栈基址。归档 SHA-256 对应本机当次构建，跨路径重建需重新关联回执。31 项宿主测试和 9 项定向 Miri 测试见 [测试名单](tests.json)。Miri 只覆盖宿主可执行逻辑。

从根目录重放。模拟器依赖位置见 P9。下列命令不覆盖归档，Node 各次输出为独立 JSON。P2 普通版运行后需重选 probe 镜像。重建旧版时在基线检出中用同样的两条 build 命令和本轮测量脚本。

```powershell
$env:CARGO_INCREMENTAL='0'
cargo test --frozen --workspace --lib --tests
cargo +nightly-2025-02-01 miri test --frozen -p tt-startup --lib
cargo +nightly-2025-02-01 miri test --frozen -p tt-composition --test dispatch
node experiments/p2/check.mjs
node experiments/p7/check.mjs
node experiments/p8/check.mjs
$env:P9_ONLY='p9,arm,pc,monitor,actuator,gateway'
node experiments/p9/check.mjs
Remove-Item Env:P9_ONLY
foreach ($t in 'thumbv7m-none-eabi','i686-unknown-linux-gnu') {
    cargo build --frozen --release --target $t -p tt-smoke --features probe --bins
    cargo build --frozen --release --target $t -p tt-irrigation --features boot --bins
}
python -B experiments/p95/measure.py
```
