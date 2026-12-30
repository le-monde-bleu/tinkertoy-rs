# P22 Gateway 只读 FrameView 实验

基于 `research/type-safe-composition` 的 `0c15ba3a`，独立分支 `experiment/p22-gateway-frame-view`。目标是消除 32 B 输入帧从静态池到任务私有数组的复制，不改变机器接口、任务数量、栈配置和 UART 业务协议。结果支持将视图作为可选配方。收益主要是观测到的活动栈深度下降，未观察到稳定的端到端延迟改善。

## 实现和不变量

- [缓冲池](../../modules/src/services/pool.rs) 仍由真实调用者绑定 Receiver，原来的独占写权、完整帧检查和一次性发布不变。接收端使用 `with_frame(&mut self, ticket, impl for<'v> FnOnce(FrameView<'v, N>) -> R)`。旧 take 复用同一校验，显式需要自有数组时仍可复制。
- S1。核验活槽引用与代次，视图构造函数私有。get 只按值返回 `Option<u8>`，不导出原子单元、地址、可写切片。返回类型 R 独立于 'v，回调不能携带视图离开作用域。借用 `&mut Receiver` 排除同一端再次申请或领取。
- S2。发布 Release 与读取 READY 的 Acquire 配对。期间状态保持 READY，槽内字节用 Relaxed 读取。回调结束才以 Release 写下一代 FREE。未返回或异常展开不会提前释放。主机展开后可重试，目标 release 采用 panic abort。限已有 CPU 写入协议，不推出 DMA 停写保证。
- S3。拒绝半帧、错池、错任务、旧票据和重放，不运行回调。读取成功后即消费，包括业务解析返回 None 的无效帧，后续请求可继续。外部副作用不保证恰好一次。通道的延迟归还、通知与确认路径未改变。
- [Gateway 系统](../../systems/gateway/src/main.rs) 的 `view` 特性包含 `batch`。[应用](../../apps/gateway/src/lib.rs) 通过按索引读字节的闭包解析，把 URI 保存为范围，直接写入原有 HTTP 输出缓冲区。没有为应用增加内核依赖。此处零拷贝只指接收交付。UART 仍逐字节填池，HTTP 生成和发送仍搬运输出。视图也可能重复读取同一字段，且占用槽位直到解析返回。

## 同轮资源和性能

ARM Cortex-M3，QEMU LM3S6965EVB，沿用 [P22 方法](../p22-eval/README.md)。单位为 B、条和 ms。活动栈列为独立峰值和 / 同时联合峰值。指令与 RTT 列为中位数 / P95。

|Gateway|Flash|非栈 RAM|RAM 预算|活动栈|指令|RTT|
|---|---:|---:|---:|---:|---:|---:|
|原版 C++ 加 UART 适配|4264|268|5452|1292 / 1012|3131 / 3464|3.934 / 4.859|
|P22 逐字 word|3892|232|6440|1024 / 1000|3692 / 4472|3.930 / 4.860|
|P22 批量 batch|4460|280|6488|1056 / 1032|2606 / 3288|3.902 / 4.789|
|新解析器加复制 copy|4658|280|6488|960 / 936|2628 / 3427|3.898 / 5.783|
|新解析器加只读借用 view|4584|280|6488|912 / 888|2546 / 3234|3.970 / 5.900|

原样 C++ 静态镜像为 4272 B Flash、268 B 非栈 RAM。动态对照复用 P22 已核验的可运行 UART 适配镜像。C++、word、batch 的本次运行 SHA-256 分别与 P22 评估归档相同。各运行版本均通过相同的 9 组分片回执。view 还通过 IA-32 v86 的 9 组业务回执，表格仅报告 ARM。栈跟踪按原工具识别的完整 Gateway 文件名定位 C++ 四个线程，首轮简写文件名导致布局检测失败，已作废并重新采集。

### 如何归因

1. 相对原批量版，view 的全窗指令中位数少 60 条（2.3%），相比运行 C++ 少 18.7%，相比逐字少 31.0%。Flash 比原批量增加 124 B。指令数低于原批量的轮次为 9/10，RTT 仅 4/10，且尾部延迟较高。QEMU 和主机 TCP 回环结果不能外推为硬件时延或能耗。
2. 独立控制解析器差异。batch → copy 联合峰值下降 96 B，copy → view 再降 48 B。三个读者的各自峰值从 272 经 240 降到 224 B。相同解析器下，省去整帧复制使中间段指令中位数从 1322 降到 1240，Flash 少 74 B。两条路径仍有静态特化和编译器栈布局差异，不能把指令差额全部视作复制循环。未降低预留栈，也未测得最坏情况上界。
3. 只读视图是有条件的取舍。对处理后即释放的请求可以采用 view。需要跨调用保留原始帧、尽早归还槽位时仍适合 take。Flash 紧张时原逐字配方最小。

## 验证与复现

与 P22 对比，foundation 源码无差异，ARM / IA-32 的可信可达行仍为 70 / 69，底座宏展开敏感行仍为 29 / 37（包括 unsafe、汇编与链接属性），上层为 0。镜像通过堆分配符号检查。交付复用静态槽位和原输出数组，未引入分配器。源文件摘要统一使用 UTF-8 和 LF。

- [功能输入与回执](results/p9.json)、[镜像布局](results/layout.json)、[栈轨迹](results/view-gateway.json)。三个独立启动的压缩 SP 记录保存在 results、trial2 和 trial3，离线逐条重放 15 份轨迹。四个任务栈与内核栈分别计算，加和与联合峰值均取三次中位数。
- [指令](results/guest.json)和 [RTT](results/rtt.json) 分开测量。每个版本每项 10 轮，每轮预热 10 次后测 100 次。五个版本轮转并交替正逆序。请求 32 B、响应 54 B。指令区间从首次 UART 接收读到末次发送写，含等待。RTT 使用无探针 TCP 回环。各段独立取中位数。[汇总及分段数据](results/summary.csv) 中 view_lower 为 view 的配对轮中位数严格更小的轮数。
- [52 项宿主验证](results/host.txt) 含 [差分测试](oracle.rs)。两份有效种子逐字节遍历全部 256 个取值，合计 16384 例，对照 P22 原应用的返回长度和成功输出。另见 [1 正 5 负编译验证](results/compile.json)、[视图和旧池的 Miri 测试](results/miri.txt)、[两平台宏展开和可达行](results/boundary.json)。测试覆盖同型异池、错槽、提前读取、重复领取、并发发布、异常输入及输出空间不足。Miri 只覆盖所执行的宿主交错。
- 复用 P22 既有工具环境。以下命令在实验分支根目录运行，测量目录必须尚不存在。三个原对照取冻结版本，新解析器两组覆盖 [inputs.json](results/inputs.json) 列出的四个源文件。引用旧脚本时仅在临时副本调整镜像选择和测量顺序。目录按作用域清理。

```powershell
cargo build --release --frozen -p tt-gateway --bin gateway --target thumbv7m-none-eabi --features boot,view
python -B experiments/p22-view/measure.py "$HOME/view-repeat"
python -B experiments/p22-view/check.py "$HOME/view-repeat"
python -B experiments/p22-view/review.py "$HOME/view-repeat"
```

离线复核归档使用 `python -B experiments/p22-view/review.py`。分支自身的 boot 和 boot,batch 也使用新解析器。希望复现原 P22 逐字、批量数值时使用上述测量脚本内的冻结源码。
