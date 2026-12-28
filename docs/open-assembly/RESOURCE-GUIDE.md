# 按资源关系组装系统

每条关系单独选。先画出谁能写、何时停写、谁确认结果、失败后谁保留原值。只要写者能在返回后继续操作，就不能只靠调用栈上的借用证明停写。功能 Module 的选择与这些关系分开。默认配方沿用 N22，框架不会自动推导设备能力。

|需要表达的关系|方式|必须保留的条件|实现入口|
|---|---|---|---|
|同一次调用内完成采样变换|Inline Stage|返回后无独立写者、取消或迟到通知，任务和消息仍可存在|[Pipeline 类型绑定](../../systems/pipeline/src/system.rs)、[任务适配](../../src/system/modules.rs)|
|所有操作都经过同一个拥有本地状态的入口|Closed Session|不得外借写权，消费失败须保留可重试状态|[Edge](../../examples/n15/edge/system.rs)、[Session](../../components/control/src/lib.rs)|
|独立超时、取消、迟到响应、背压|Endpoint|请求标识或有依据的对端约束，区分本地取消与设备停写|[Sampler](../../examples/n15/sampler/system.rs)、[协议配对](../../systems/common/wire.rs)|
|另一构件持有真实写权|Channel|取得凭证、确认停写、归还，另行检查通知和交付|[日志](../../tools/n27/client/src/journal.rs)、[独立写者](../../tools/n27/writer/src/lib.rs)|

## 最小操作

在 examples/n15 下相应应用目录执行，确保 Cargo 读取父目录的 .cargo/config.toml。使用仓库固定环境和已就绪的离线依赖。IA-32 把目标换成 i686-unknown-linux-gnu。每个子工程的输出在自己的 target/<目标>/release/node。

```powershell
# 从仓库根目录开始
Push-Location examples/n15/pipeline
cargo build --frozen --release --target thumbv7m-none-eabi --features inline-stage
cargo build --frozen --release --target thumbv7m-none-eabi
Pop-Location
Push-Location examples/n15/edge
cargo build --frozen --release --target thumbv7m-none-eabi --features closed-session
cargo build --frozen --release --target thumbv7m-none-eabi
Pop-Location
Push-Location examples/n15/sampler
cargo build --frozen --release --target thumbv7m-none-eabi
cargo build --frozen --release --target thumbv7m-none-eabi --features one-shot,single-peer,one-buffer
cargo build --frozen --release --target thumbv7m-none-eabi --features draining,drain-peer,private
Pop-Location
```

Pipeline 去掉 inline-stage 恢复 ChannelStage。Edge 去掉 closed-session 恢复 WithQueue 和 Channel。Sampler 默认 Tagged，只有真实设备满足单终止或有序屏障时才能声明相应对端。上述 Cargo 特性属于示例。下游可直接用 Rust 类型绑定，见[四种方式混用](../../tools/n27/client/src/lib.rs)和[系统入口](../../tools/n27/node/system.rs)。其中 Link 处理请求，Calibrate 同步变换，ClosedSession 管理控制状态，log 特性给独立日志写者加入 Channel。关闭 log 同时失去这项功能。

## 拒绝与故障定位

- Edge 的 closed-session,shift 会被编译拒绝。需要可换通知队列时保留 WithQueue。只需要封闭状态时移除 shift。
- Sampler 的 one-shot 缺少对端声明，draining,single-peer,private 也不合法。即使已配对，one-shot,single-peer 在默认共享双缓冲下仍被拒绝。无标签协议需要单缓冲或私有客户，重叠客户必须保留标签。对端未知时保留默认 Tagged，不能为了编过而伪造声明。
- Channel 归还需要 Stopped。stop 失败时保存原写者并重试，不能凭超时或已通知直接复用缓冲区。重复交付先查槽位身份与消费清槽，再查通知队列。
- 行为相同时仍需区分协议字节与地址。ARM Pipeline 的首帧带栈基址。Edge 告警帧携带现场地址。先在同一镜像核对恢复顺序，再比较业务字段。IA-32 体积异常先比较 .text、.rodata 和路径字符串。证据漂移时保留保护并重验，勿手改授权摘要。

[验收矩阵与边界](N30.md) · [实验复核](../../tools/n30/README.md)
