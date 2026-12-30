# P10.10　Module 依赖与同配置对照

以 P10.9 工作区为基线。用 [before.patch](before.patch) 在临时副本恢复六个输入文件，核对 [before.json](before.json) 和 [after.json](after.json) 的核心源码 SHA-256。两次构建均用独立临时目录，使用同一份下游代码、系统配方与编译配置。补丁只用于复现。

## 依赖边界

- [check.py](check.py) 检查工作区依赖，再按允许的依赖闭包用 rustc 单独编译七个上层 Module。memory、syscall 各自独立，dispatcher 只需 syscall，task 依赖 memory 和 syscall，scheduler 依赖 task，execution 依赖 scheduler 和 task，services 依赖 dispatcher、scheduler、task、syscall。底座保持独立，Constraints 随接口检查。脚本不是完整的 Rust 语法分析器，不判别所有传递依赖、别名和 cfg 路径。
- [服务替换](../../modules/tests/job_service.rs)以单槽控制器验证成功、拒绝与二次撤回。原有 Controller 直接调用接口保留。[客户端替换](../../composition/tests/typed.rs)用直接匹配替代表路由。内置客户端检查 ID 和操作凭证，目录由原表导出。自定义目录的行为一致性仍由实现者负责。
- [44 项主机测试](host.txt)、[独立构建及三个负例](check.txt)、[旧约束回归](constraints.json)通过。旧脚本的 p96 键代表当前候选，ARM 24 项、IA-32 6 项。fmt 和 Clippy 通过。

## 规模与复杂度

沿用 experiments/tools/n21/scope.py 的有效行和词法计数，在 foundation、modules/src、composition/src 下统计 24 个 Rust 或汇编文件，排除测试尾段。有效行 2962 → 3016，公开 trait 34 → 36，函数计数 278 → 282，分支 140 → 140，循环 17 → 18，短路 86 → 88，unsafe 命中行 46 → 46。新增循环从静态表推导集合，新增短路在常量断言中。计数不等于运行时指令或圈复杂度。

## 资源与行为

下表单位 B。两版各六次启动，输出一致。代码列为 ARM 有内容的分配节总长或 IA-32 的 PT_LOAD 文件字节和。加载内存为 PT_LOAD 内存长度之和，包含代码。BSS、机器状态、任务栈预留可能重叠，不相加。

|平台|配方|代码或加载文件量 前 → 后|加载内存 前后相同|BSS|机器状态|静态栈区|
|---|---|---:|---:|---:|---:|---:|
|ARM|类型化任务服务|4012 → 4012|5204|152|148|1040|
|ARM|双任务通知|6320 → 6320|8472|72|72|2080|
|ARM|时钟|1316 → 1316|2364|8|4|1040|
|IA-32|类型化任务服务|5759 → 5759|28559|22788|148|4096|
|IA-32|双任务通知|12167 → 12167|38979|26808|72|8192|
|IA-32|时钟|2219 → 2219|24875|4|4096|

双任务通知与时钟均沿用 P7 寄存器探针。没有发现 __rust_alloc 符号。三个镜像的 ELF 哈希发生变化。未测活动栈、时延或其他配置。替代控制器和直接匹配在主机测试，两端测的是保持既有控制器与表路由时框架改动的增量。

[裁剪检查](prune.json) 单独构建带标记的固件。两端均在 P2、Clock、Gateway、Monitor、Field 五个配方复查六条路径，Monitor 全部消除，Field 保留类型化调用与服务适配。仅限所测路径，诊断镜像不用于资源对照。

## 复现

在此版本仓库根目录执行，沿用 P10.9 的两平台工具和同级 tinkertoy-rs-open 依赖。Python 仅用于实验。

```powershell
cargo test --workspace --lib --tests --frozen
cargo fmt --all --check
cargo clippy --workspace --all-targets --frozen --no-deps
python -B experiments/p1010/check.py
python -B experiments/p96/check.py
$env:CHECK_TRIM='1'
python -B experiments/p1010/measure.py
```
