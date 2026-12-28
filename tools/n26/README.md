# N26 复核与重测

完整 Git 检出根目录运行 `python -B tools/n26/check.py`，禁止 -O。复核使用仓库内的压缩 ELF、LLVM IR、执行轨迹、构建回执与文件清单。需要 N25 复核环境和 Python capstone，不需要原始大压缩包，不启动目标机。仅在 target 中生成测试驱动。

## 独立重建

沿用 [N25 环境](../n25/README.md)，使用独立检出及空测试目录，预先备份当前结果和授权表，保证 $HOME/N26-unified 尚不存在。先准备 Rust 1.82、nightly-2025-02-01 Miri、QEMU 及跟踪插件、IA-32 v86、离线依赖和 PowerShell 7。仅重新提取历史 96 B 对照时需要用户提供的第六轮原始归档。下面的相对路径假定归档位于仓库同级目录。所有实验都要在同一版本上运行，不复用已修改的副本。

逐行执行，任一命令失败都停止。review.py 核验两平台全保护候选的历史、绑定和机器现场后再执行 pin，后者更新 open.tsv 和两份回执。临时副本在 --record 前保留，禁止并行修改同一副本。

```powershell
$env:PYTHONUTF8=1
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
python -B tools/n26/prepare.py
pwsh -NoProfile -File target/n26run/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File target/n26run/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File target/n26run/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File target/n26run/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
python -B target/n26run/review.py
pwsh -NoProfile -File target/n26run/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File target/n26run/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
foreach ($a in 'arm','ia32') {
    foreach ($k in 'ir','markers','exclude','matrix') {
        python -B "target/n26run/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    foreach ($k in 'inline','cut','more','layout') {
        python -B "target/n26run/p-$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    python -B tools/n26/edge.py $a
    if ($LASTEXITCODE) { throw $a }
    python -B tools/n26/prune.py $a
    if ($LASTEXITCODE) { throw $a }
}
python -B target/n26run/p-trace.py
pwsh -NoProfile -File target/n26run/probe.ps1
python -B target/n26run/downstream.py
pwsh -NoProfile -File target/n26run/p-test.ps1
python -B target/n26run/p-reject.py
pwsh -NoProfile -File tools/n26/test.ps1
python -B tools/n26/privacy.py
python -B tools/n26/alarm.py
python -B tools/n26/history.py "../Tinkertoy-第1至6轮实验完整归档.zip"
python -B tools/n26/fallback.py
python -B tools/n26/check.py --record
python -B tools/n26/check.py
```

## 证据

- [归档](../../results/open-assembly/n26/) 中 applications、comparison、defaults、station-comparison 和 scope 为 N25 → N26。N25 的 Pipeline 测试由 prepare 生成的 p- 前缀驱动复跑。历史实验脚本不写入生产源码，系统构建仍是 Cargo 原生命令。
- edge.py 在 equal26 副本先构造完整 WithQueue，再启用 closed-session，复用既有 Edge UART 判据，追加 18 条延迟 ACK 命令。queue-* 和 close-* 保存原始消息及压缩镜像。edge.json 按目标与配方聚合，alarm 保存两种实现配对的 ARM 跟踪。prune 必须在 edge 之后，在同一副本中扰动未选方法体，结束时还原。
- test.ps1 比较逐步行为，完整 16 位耗尽测试仅在本机运行。privacy 单独验证接口边界。history.py 读取第六轮 F、R 的源码片段及 F、fallback 两份 ARM ELF，与 N21 同路径重建对照。fallback.py 复测 IA-32。静态栈帧分析依赖本次目标和编译选项。工具版本变化可能需要重新审核断言。详见 [报告](../../docs/open-assembly/N26.md)。
