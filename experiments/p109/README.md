# P10.9　应用独立性与 N30 复用审查

基准为 N30 `b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92`，行为对照取 [P10.8](../p108/uart.json)。本次按当前工作区的依赖边界审查，没有逐行验证历史分支的所有实现。

|候选实现|决定与依据|
|---|---|
|N30 `src/system/app.rs` 和三个应用|移除统一应用入口 trait 和空 App 包装。可替换的是端口实现，SensorPort、ValvePort 跟随使用者。系统直接传入端口或处理函数。|
|`src/services/wire.rs` 和旧协议库|保留有界解析和编码。阈值、阀门状态、网关转换各归应用。8 B 帧属于系统，不要求应用共享协议或依赖框架。|
|同步处理和服务路由|仅一次调用的处理函数改用 FnOnce，删掉 Process 和重复长度过滤。保留可实际切换的服务提供者、事件策略和静态映射。|
|任务、调度、内存与机器路径|保留按能力约束、常量容量检查和独立机器入口。它们服务于多个配方，不需要知道应用名称。没有迁入历史角色解析或额外引入 Constraints 注册表。|

独立使用时复制单个应用的 Cargo.toml 和 src。新系统在自己的 Cargo.toml 引用该应用，以本地类型实现所需端口，在配方中选择具体业务函数。`apps/*/system.toml` 是历史工具输入。仓库内新增包若加入工作区，仍需更新工作区成员。

## 复核

在仓库根目录执行，沿用 P9 的仿真依赖。PowerShell 输出以 UTF-8 保存。先核验镜像再清理 target。

```powershell
python -B experiments/p109/independent.py
cargo test --workspace --lib --tests --frozen
cargo fmt --all --check
cargo clippy --workspace --all-targets --frozen --no-deps --message-format short
python -B experiments/p96/check.py
$deps = (Resolve-Path ../tinkertoy-rs-open/target).Path
node experiments/p2/check.mjs "$deps"
$env:P9_ONLY = 'arm,pc,p9,gateway,monitor,actuator'
node experiments/p9/check.mjs "$deps" > experiments/p109/uart.json
python -B experiments/p108/check.py experiments/p109
```

- [独立构建](independent.json)每次使用全新临时目录，仅一个应用包，零依赖，主机测试及 ARM、IA-32 release 库构建通过。没有在仓库外单独启动应用库。
- [主机](host.txt) 42 项通过。[约束](constraints.json)中 p95 为旧对照，p96 为脚本沿用的当前候选键，ARM 24 项、IA-32 6 项，正负例均符合预期。检查覆盖已表达的条件，不证明约束完备。
- [启动与探针](smoke.json) 4 组通过。[串口](uart.json) 6 组通过，输入、分片和业务输出与 P10.8 一致。Monitor、Actuator 的启动地址按 ELF 单独核验。没有以行为一致推断体积一致。
- 历史 P10.7 重放使用 [还原补丁](../p107/restore.patch)恢复旧同步接口，应用和其他灌溉源码来自固定版本。核对 [P10.7 输入哈希](../p107/results/p107/stats.json)中非 field 项，补丁不参与系统构建。
