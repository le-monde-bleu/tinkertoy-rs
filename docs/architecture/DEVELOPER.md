# 在独立工程中接入事件系统

以 [Thermal](../../systems/thermal/main.rs) 为例。它是一个温度告警系统。两种板卡共用业务、调度和绑定，分别由 Cortex-M3 的异常入口与 IA-32 的陷阱入口运行。下列路径都从仓库根开始。

## 三个接入点

1. **应用**放在 [temperature](../../extensions/developer/temperature/src/lib.rs)。这个 no_std 包无依赖，只定义探头的输入范围和告警条件。修改阈值只影响该包和预期输出。应用不直接访问串口或调度器。
2. **构件**放在 [urgent](../../extensions/developer/urgent/src/lib.rs)。它仅依赖 tt-interfaces，实现 [Scheduler<4>](../../interfaces/src/modules.rs)。0 留给空闲入口，1 至 3 每槽最多一个活动或等待请求。运行中的处理函数执行到结束，等待者按槽号从高到低选择，最后恢复首次投递保存的父栈。重复或非法投递返回错误且状态不变。移植其他策略时先跑拒绝、顺序与父栈恢复测试。
3. **系统**放在 [systems/thermal](../../systems/thermal/Cargo.toml)。独立 Cargo 工程的包名为 image-thermal，二进制名与目录名相同。build.rs 选择 event_image，不设置 monitor 或 actuator。main.rs 装配 Urgent、Registry、Managed、Direct 和 ARM 栈分配器。arm.rs 和共享 PC 入口负责启动。[bindings.rs](../../systems/thermal/bindings.rs) 提供 entries 和 incoming。回调只通过服务投递、读值、发包和结束事件。旧应用的处理函数替换白名单不适用于新系统，未开放此服务。

新增同类系统时复制 systems/thermal 到新目录，修改包名、二进制名、ROLE、依赖、组合类型和绑定。为新的应用包、构件包更新其独立工作区成员表，再用 cargo generate-lockfile --offline --manifest-path 指向对应的 Cargo.toml。选择系统时显式传入目录名。无参数构建仍只覆盖四个原系统。可执行新系统需要板级入口、注册表容量和服务语义相容，当前示例只验证四槽共享栈事件模型。

## 构建与验收

使用仓库既有的 Rust 1.82.0、thumbv7m-none-eabi、i686-unknown-linux-gnu、Python .emu、xPack QEMU、Node 和 v86 环境。在仓库根执行下列命令。capture 和独立构建会更新 P7 实验文件，建议在临时检出中执行。

~~~powershell
cargo test --offline --locked --workspace --manifest-path extensions/developer/Cargo.toml
python tools/system_build.py thermal --lint
python tools/system_build.py thermal
python tools/p7_client.py capture
python tools/p4_isolated.py --thermal
python tools/p7_client.py check
~~~

串口沿用小端 8 字节帧，字段依次为 0x4657、16 位类型、32 位值。启动类型为 15。类型 40 表示 0 到 125 摄氏度整数。请求方一次只发一个有效样本，收到类型 41 遥测后才能发送下一样本。温度达到 80 时先收到类型 42 的告警，再收到 41。系统先投递遥测槽 2，再投递告警槽 3。观察相反的输出次序可以区分 Urgent 与先入先出。两端仅有一个最新值槽，未承诺流水输入下逐样本交付。

[验收程序](../../tools/p7_client.py) 对 0、79、80、125、30 分别前置错误魔数、未知类型和越界读数。检验输出字节及顺序、ARM 水位、IA-32 指令和独立构建结果。离线 check 不启动模拟器。

## 重做 P7 全量实验

在具有完整 Git 历史和 P6 离线依赖的工作树中运行。新目录不得已存在。脚本检出固定的 P6，确认工作树干净，在临时目录复制工具链、模拟器、第三方源及 [P7 输入清单](../../results/architecture-p7/inputs.json) 对应的当前文件。保留原仓库和历史档案。重建程序串行运行，遇到首个失败退出。输出位于新检出的 results/architecture-p7。

~~~powershell
$dest = Join-Path $HOME ('tt-p7-' + [guid]::NewGuid().ToString('N'))
python tools/p7_clean.py $dest
Set-Location $dest
python tools/p7_rebuild.py
~~~

[完整命令](../../tools/p7_rebuild.py) 和 [离线输入](../../tools/p7_clean.py) 以本轮 Windows 环境为准。仅复核归档时可在原工作树运行以下命令。

~~~powershell
python tools/p7.py check
python tools/p7_client.py check
python tools/p7_variants.py check
python tools/p7_matrix.py check
python tools/unsafe_audit.py
~~~
