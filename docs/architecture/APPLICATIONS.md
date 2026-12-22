# P3 应用入口与开发指南

先选一个应用包，查看它使用的 [tt-api](../../api/src/lib.rs) trait。应用可以在主机上直接调用。ARM 与 IA-32 上运行的任务使用同一份应用源码，由各镜像提供绑定。

| 应用 | 可直接调用的函数 | 服务接口 | 镜像中的入口 |
|---|---|---|---|
| [Monitor](../../applications/monitor/src/lib.rs) | input、sample、notify | Sensor、Output | [reader、reader_wet、dry、wet](../../bindings/monitor.rs) |
| [Actuator](../../applications/actuator/src/lib.rs) | input、open、alert、close | Valve、Output | [open、alert、close](../../bindings/actuator.rs) |
| [Gateway](../../applications/gateway/src/lib.rs) | step 处理一帧，run 循环接收 | Packets、Output | [translator](../../bindings/gateway.rs) |
| [Lifecycle](../../applications/lifecycle/src/lib.rs) | parent、child、worker、batches | Tasks、Batch、Output | [parent_body、child_body](../../bindings/lifecycle.rs) 和 [IA-32 动态批次](../../systems/lifecycle/policies.rs) |

## 以 Monitor 为例

传感器读数为 29 时，sample 在 Dry 状态投递一次事件。notify 发送 DRY 消息，只有发送成功才把下一次采样切换为 Wet。随后只有读数大于 50 才切回 Dry。事件表中存储的是真实处理函数地址，地址由绑定层选择，应用只传入 Threshold。读取阈值和协议编码使用纯 Rust [协议库](../../protocol/src/wire.rs)，无寄存器操作。

在外部 Cargo 工程添加 tt-api 和 tt-monitor 的路径依赖，路径分别指向本仓库的 api 与 applications/monitor。以下主机程序不需要内核包。可执行的独立测试见 [p3_client.py](../../tools/p3_client.py)。

~~~rust
use tt_api::{Output, Sensor, Threshold};

struct Client(Vec<Threshold>);
impl Output for Client {
    fn send(&mut self, bytes: &[u8]) -> bool { bytes.len() == 8 }
}
impl Sensor for Client {
    fn moisture(&mut self) -> u32 { 29 }
    fn post(&mut self, event: Threshold) { self.0.push(event) }
    fn replace_reader(&mut self, next: Threshold) { self.0.push(next) }
}
fn main() {
    let mut client = Client(Vec::new());
    tt_monitor::sample(&mut client, Threshold::Dry);
    tt_monitor::notify(&mut client, Threshold::Dry);
    assert_eq!(client.0, [Threshold::Dry, Threshold::Wet]);
}
~~~

## 运行与扩展

在仓库根目录运行 cargo test --test applications 检查主机行为，运行 python tools/p3_client.py 检查独立构建。后者在临时目录只复制 api、protocol、applications，执行一个主机端实例，对两个目标编译全部应用，再逐一尝试导入七个未声明的内核依赖。通过条件为合法工程成功且所有非法导入返回 E0432。

新增应用时可以参考现有包的 Cargo.toml，声明所需的接口，实现普通泛型函数，在主机端用自定义服务对象测试。要求包级 no_std 和 forbid(unsafe_code)。只有新应用需要额外能力时才需要扩展接口。独立目录里没有平台入口、内核服务和链接脚本，编译产物为应用库。

要生成可启动镜像，还需把回调接入 bindings，选择任务、栈和事件表。当前 [ARM](../../systems/common/arm/mod.rs) 和 [IA-32](../../systems/common/pc/mod.rs) 仍需分别接入新角色。服务号、裸地址、返回约定、失败终止、栈边界和堆检查由绑定或镜像负责。事件回调在 ARM 通过 LR 返回到 exit，IA-32 显式发出任务完成服务。任务状态、执行队列和设备对象不进入应用包。

接口和 Cargo 依赖限制用于防止误用。可以改写 Cargo.toml 或镜像入口的开发者仍然能够改变依赖关系。应用与内核运行在同一地址空间，不能用这些测试证明恶意代码隔离。独立镜像的入口和构建方法见 [P4 系统组装指南](SYSTEMS.md)。
