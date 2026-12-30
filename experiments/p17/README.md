# P17　四种资源操作方式与混合系统

输入版本为 P16 `7fada97b`。参考 [N30 混合下游](https://github.com/le-monde-bleu/tinkertoy-rs/blob/b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92/tools/n27/client/src/lib.rs) 的校准规则、控制阈值和日志预留顺序。原示例用命令推动日志步骤，本轮改用真实 CPU 工作任务。采集对端由系统服务提供确定输入，不涉及物理传感器。

## 绑定和状态归属

|连接|接线|实际保留的保护|
|---|---|---|
|采集 Endpoint|[Pipeline](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/mixed/src/lib.rs) 使用 [Endpoint](../../modules/src/services/full.rs) 和一个业务 FIFO|本连接内 checked_add 签发标签，同一时刻只允许一个未决请求。resolve_if 先验标签再调用入队，队满不消费标签。取消后迟到响应不能调用入队|
|校准 Inline Stage|[inline](../../modules/src/services/local.rs) 对弹出的值作一次作用域内可变借用，Stage 是 FnMut|拒收超出 125 的原始读数，默认加 2 并在 125 饱和。泛型返回类型独立于借用期，不能返回该临时引用|
|控制 Closed Session|[ClosedSession](../../modules/src/services/local.rs) 独占待提交值，使用独立、不回绕的会话编号|日志预留失败返回 None，原编号和值继续可用。成功后清除，重复提交不会再次触发回调|
|日志 Channel|[journal](../../systems/mixed/src/journal.rs) 绑定一槽一字节、Direct 和 Auto|管理者唯一持有接收端。写者只通过一次性 Loan 填充，封存、停写、归还、通知、领取、提交、确认分开。只有这条连接需要池和独立写者|

[机器配方](../../systems/mixed/src/main.rs) 只指定 Jobs、校准函数和任务布局。只替换 Jobs 或 Stage 不触碰任务表。日志槽数和帧宽度属于存储选择，Port 和 Mode 决定归还接口与记录布局。示例开关 journal 位于下游工程。框架没有统一的最大状态区、全局模式枚举或运行时组装器。[Gateway](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/irrigation/src/gateway.rs) 保留原有逐字与 batch 两个配方，共用原独立 [Pool](../../modules/src/services/pool.rs)，不强制绑定 Channel。脚本核对这些路径、foundation 和 composition 相对 P16 未修改。

## 输入、故障和修正

1. 请求 1 尚未结束时拒绝重叠请求，随后模拟超时取消。请求 2 期间拒绝旧标签 1 和越界读数 126，接受 78。请求 3 的 20 遇队满，先处理 78，再以同一标签重试。
2. 校准得到 80，日志预留成功后提交高温控制。工作任务持有封存凭证并切回主任务。此时完成可接受，停写确认仍失败。下一控制值 22 因日志忙暂停。第一条日志确认后重试，得到低温控制。两个值分别经实际写入、读取比对和一次确认。
3. 初版 ARM 在第二次写入时停在 MIX TAG RETRY。底座 [finish(sp, request, v)](../../foundation/common/port.rs) 给发出调用的帧写回结果。初版把 BEGIN 返回值当作工作任务的响应，首代碰巧同为 0，次代标签 4 暴露错误。现在主任务恢复后从 Sealed 状态显式读 TAG，DONE 给写者返回自己的状态码。保留两次同槽复用作为回归条件。

## 实验结果

[镜像、符号与运行回执](results/machine.json)，单位 B。ARM 文件含向量表与初始化数据。IA-32 按 PT_LOAD 汇总，内存含栈。关闭日志只编译检查，不作运行或同功能性能对照。

|目标|日志|文件|.bss|tt_stacks|PT_LOAD 内存|
|---|---|---:|---:|---:|---:|
|ARM|开|9732|32|3104|12868|
|ARM|关|5743|0|2064|7807|
|IA-32|开|13307|30860|12288|44179|
|IA-32|关|8347|26736|8192|35095|

ARM 的 .stacks 独立，表内未计链接脚本额外保留的 2048 B MSP。IA-32 的 .bss 已含任务栈。开启时两端均有 8 B JOURNAL 和独立 writer 符号，关闭时两者均消失。差额还含任务、切换、测试断言及日志输出，不能归为单一契约开销。编译条件排除日志模块，ELF 作为交叉证据，符号缺失单独不能证明无内联代码。四个镜像均未见堆分配入口。两端日志版输出相同。

```text
MIX TAG RETRY
MIX LOG 2 ACK
MIX HOT 80 COOL 22
```

[编译](results/compile.json) 1 正 6 负，覆盖引用逃逸、封闭会话外借、Endpoint 冒充停写、缺少归还绑定和未封存即发布。[宿主](results/host.txt) 6 项含原 Full 回归及[替换实验](https://github.com/le-monde-bleu/tinkertoy-rs/blob/85fa0f2ddc40becaf8ee5945a754085703c2854b/systems/mixed/tests/local.rs)。同一输入分别换入另一个单槽队列、等价校准函数、Split 日志端口。后者保持 Auto，自动恢复独立记录。[Miri](results/miri.txt) 只测新增三项。未重跑历史性能矩阵。

边界包括可信接线、从空开始且符合 FIFO 约定的 Jobs、输出在范围内的校准器及失败无不可逆副作用的回调。会话编号只在单个实例内有效。短借用限制引用逃逸，不能证明任意外设已经停写。日志交付仅验证内存内的读回和确认，不保证断电持久化。

## 复验

仓库根目录执行 `python -B experiments/p17/check.py`，也可单独传 verify 或 machine。依赖与 P16 的 Cargo 目标、Miri、pyelftools 和相邻模拟器工具目录相同。[工具链](results/tools.json) 的 archive 只标识基线子集，脚本在临时副本覆盖本轮源码。运行期不需要 Python。构建命令为 `cargo build --frozen --release -p tt-mixed --features boot,journal --bin mixed --target thumbv7m-none-eabi`，IA-32 替换目标为 `i686-unknown-linux-gnu`。
