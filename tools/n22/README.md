# N22 复核和重测

## 仅读取归档

在根目录执行 `python -B tools/n22/check.py`。需要本仓库的 Git 历史、Windows Rust 和既有实验驱动的 Python 依赖。禁止 -O。只在 target 下创建测试驱动副本，复核已归档的 ELF、IR、符号回执、逐段摘要、测试历史、原始轨迹和输入文件。不会重新启动目标机。N21 固定在 83ddeb829e265b6dd4a7ca15ca0c95c09c734ac4，N20 仅供原测试驱动复核历史行为。

## 独立重测

沿用 [N21 环境](../n21/README.md)，使用包含历史记录的独立工作树和 PowerShell 7。保持旧结果只读备份。重测会在本检出内写新审查材料和结果，不要覆盖唯一副本。Rust 主机探针额外使用锁定的 syn 和 proc-macro2，仅负责语法定位，不进入目标依赖。首次在可联网环境用 `cargo build --locked --manifest-path tools/n22/probe/Cargo.toml` 准备，随后可用 --frozen。

1. 在根目录运行 `python -B tools/n22/prepare.py`，将现有 47 组实验驱动重定向到 N22，在 target/n22run/jobs.json 核对实际命令。脚本只调整测试驱动、路径、结果键和镜像留存，不生成内核源码。安装目录 $HOME/N22-unified 必须唯一且尚不存在。
2. 按下面顺序执行。每行失败都应停止。review 先用空授权表生成两个目标的全保护候选。检查 target/n22/kit-架构/target/candidate 的执行历史、绑定、ARM 切换及 IA-32 现场与 N21 一致后，再执行 pin。pin 会校验这些条件并更新本检出内的 open.tsv 和 review 回执。

```powershell
pwsh -NoProfile -File tools/n22/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File tools/n22/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File tools/n22/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File tools/n22/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
pwsh -NoProfile -File tools/n22/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File tools/n22/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
```

3. 保留 target 下 final22 和 defaults22 两套工作副本，按下面顺序分别对 arm 和 ia32 执行，不能并发修改同一份副本。ir.py 用相同 LTO 参数增发 IR 并核对所有 SHF_ALLOC 节。N21 旧镜像与 IR 已在 ir 目录冻结，通常只重建 22。若仍有产生旧数据的原始 target/defaults21-架构 及相同绝对路径，可另行传入 21。两份 N21 IA-32 旧镜像的行号差异详见 [报告](../../docs/open-assembly/N22.md)。此例外不适用于 N22。

```powershell
python -B tools/n22/ir.py arm 22
python -B tools/n22/markers.py arm
python -B tools/n22/exclude.py arm
python -B tools/n22/matrix.py arm
```

4. markers 在独立副本给非 const 函数体加标记。exclude 和 matrix 仅扰动未选文件，在 finally 中还原输入。若进程被强制终止，应从对应 apps 或 defaults 组重建临时副本。不要在源码变化后使用 --resume。运行 `python -B tools/n22/check.py --record` 生成汇总，再执行不带 --record 的复核命令。退出码、校验摘要、Miri 次数和角色映射均有检查。重测结果可能受绝对路径、工具链及中断时机影响。

## 结果目录

[归档](../../results/open-assembly/n22/) 中 defaults、comparison、applications、station-comparison、scope 是 N21→N22，since-n20 开头的是继承驱动的历史对照。audit.json 保存默认应用的正负探针与硬件功能矩阵。ir 保存默认测试 ELF 和 post-LTO IR 压缩证据，markers 保存插桩 IR 和默认应用反向测试。symbols 及 exclusion 保存矩阵的符号检查与装载节摘要，完整 Cargo 缓存和临时工程均不入库。
