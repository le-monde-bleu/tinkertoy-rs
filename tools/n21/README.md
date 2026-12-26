# N21 复核与重测

从仓库根目录运行 `python -B tools/n21/verify.py`。要求有 N20 提交、Python、仓库的 ELF 解析依赖，不可用 -O。只复核不重测，约 12 MB 的结果包括原始压缩轨迹。校验 N20 文件、两版源码统计、镜像记录、UART、轨迹、授权和任务回执。Miri 与编译负例的回执不能代替重新运行。

## 重测

使用独立检出，沿用 [N20 环境](../n20/README.md)，PowerShell 7、Windows Rust、两目标、Miri nightly-2025-02-01、QEMU 及跟踪插件、IA-32 测试工具和已预热的离线依赖。保留 Git 历史。准备空的外部位置 $HOME/N21-unified（路径本身不能存在）。在根目录准备 target，设置 PYTHONUTF8=1、PYTHONDONTWRITEBYTECODE=1、CARGO_INCREMENTAL=0、CARGO_NET_OFFLINE=true。不要在唯一的结果副本上重测，pin 会更新当前检出的审查回执。

[commands.json](commands.json) 每个键对应一组 PowerShell 命令。先检查命令，再按下面顺序在独立 PowerShell 进程中逐条执行。每组用 `& { ... } *> target/x21组名.log` 收集输出，紧接着用 `Set-Content target/x21组名.exit $LASTEXITCODE` 记录。异常、非零退出或不符合预期的拒绝要停止，不能沿用旧回执。每个进程从根目录开始，避免串用环境变量。

1. root、isolate、ready、req、checker、life、thermal、station、routes、arm、ia32、limits。
2. install，再跑 fieldarm、fieldia32、outer。外部 kit 保持只读。
3. relay、relayarm、relayia32、prior、level、windows、levelarm、levelia32、controlsarm、controlsia32。历史控制组从 Git 提取到临时目录，不链接进当前系统。
4. contracts、fullarm、fullia32、reviewarm、reviewia32。先看两个 target/n21/kit-架构/target/candidate 的完整历史、切换和绑定。确认与 N20 审查范围一致再运行 pin。runarm、runia32、stack。两端分别先 drift 后 bind，之后执行 `Copy-Item target/bind21*.json results/open-assembly/n21/review`。
5. appsarm、appsia32 全矩阵，recipesarm、recipesia32 扩展配方，defaultsarm、defaultsia32 默认清单。trace、stress 使用 defaultsarm 留下的原始 ELF。单项重测示例为 `python -B tools/n21/apps.py arm edge,thermal --defaults`。同一架构同一组不能并发写入。不要使用 --resume 混用历史结果。
6. `python -B tools/n21/verify.py --record` 更新汇总和摘要后再只读复核。新测量保留原始回执与原有失败记录的区别。early-edge.json 是修复前诊断，不属于重测通过条件。归档中的 47 组按最终重放命令组织，开发时按角色分批续跑，修复后覆盖受影响角色、默认镜像及其轨迹。完整记录以逐例 JSON 为准。

历史路径（旧角色生成、原有配方用堆、旧板级包）需要在 N20 或对应的原始提交复现。当前八应用仅需在相应 examples/n15 子目录中用 Cargo 构建。Python、QEMU 及跟踪插件只在实验时使用。

