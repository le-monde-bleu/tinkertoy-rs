# N20 验收与复现

从研究分支根目录操作。只读复核使用 `python -B tools/n20/verify.py`，需要 Git 中可读的 N19 提交、Python 和仓库既有的 ELF 解析依赖。禁止用 -O。只查生产源码可加 `--scope`。复核会读取原始记录和压缩轨迹，不运行目标机。

## 重新测量

沿用 [N19 环境](../../docs/open-assembly/N19.md)，需要两个 Rust target、nightly-2025-02-01 的 Miri 及离线缓存、ARM QEMU 和 sp.dll、IA-32 启动依赖。Python 只编排实验。具体命令、输入文件与环境变量见 [commands.json](../../results/open-assembly/n20/commands.json)。以下名字约定相对同一父目录，另选空目录复现，避免覆盖已有工作树或归档。

1. 先设 env。setupA 建立 20test，核验 pins36 后在其中执行 legacy。依 setupC 在 10work 执行 compat。保留原始固定依赖和 N4 路径对照。setupBD 建立两个独立的 N19 检出，o020 为 B，f020 为 D。给 D 复制 overlay 六个文件，用 git add -N assembly/arm.rs assembly/ia32.rs 让导出器能枚举新增输入。B 不覆盖源码。
2. 按 common、B、D 分组执行。common 的 levelarm 和 levelia32 在 B 跑历史配置，在 D 仅追加 fixed。B 的 paths 等兼容组结束，collect 等旧基线和路径对照齐备。B 和 D 的 N14 任务分别按 [replay.ps1](../n14/replay.ps1) 中同名任务执行，使用 candidate_env，保留 target/n14 下的回执。B 的 sections20 需要 o017 中的原始授权镜像。B 的 cases 后再跑 activity，两轮分开存档。
3. D 的 full 与 review 用全保护。逐项对比 N19 已审查记录，核对绑定、执行历史、切换和返回值。仅本次输入与已审核摘要一致时，才从本分支复制 open.tsv 和两个 review/*.txt 至 D 的 host/contract-check。把 D 两份 kit 的 target/candidate/*-review.json 放入根目录 results/open-assembly/n20/review。再跑 run、drift、stack，drift 结束后按架构各跑一次 bind20。漂移试验只改导出的临时副本。不得自动批准其他输入。
4. D 的 install20 使用空的仓库外目录，之后执行 stations 和 fields。站点驱动 stations.py 复用 N18，用新的非法栈诊断。六个 stations 回执依次为 station20、n18arm、n18ia32、outer18、irq18、limits18。fields 按架构命名 field20arm、field20ia32。
5. 主树执行 root 的 isolate20、routes20、recheck20。最后一项需要原 N19 的 f019 双任务 ELF 和新 D 的对应 ELF，均须与记录的 SHA-256 匹配。若仅复核既有数据，可直接重放归档中的六条轨迹。重新生成同路径 IA-32 数据时临时目录名可能影响绝对字节数。
6. 每组命令保留标准输出及错误到 target/组名.log，紧接着记录退出码到同名 .exit。common 和 N14 组放 target/n14，其他组放 target。B 的 levelarm、levelia32 两份历史对照回执在索引中分别命名 controlarm、controlia32。具体名称见 [jobs.json](../../results/open-assembly/n20/jobs.json)。组合命令的任一步失败都应停止。然后在主树按 root.collect、record、verify 顺序执行。record 更新派生数据和索引，不能代替重新测量。采集器拒绝早于 pins36 的回执，对两个独立克隆额外排除早于检出完成时 HEAD 日志的文件，并校验 D 源码、镜像和审查记录。

完整结果的口径及限制见 [N20](../../docs/open-assembly/N20.md)。
