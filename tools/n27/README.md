# N27 复核与重测

在完整检出的仓库根目录用 `python -B tools/n27/check.py` 校验归档。需要 N26 提交可由 Git 读取、[N26 环境](../n26/README.md) 的 Python 依赖及 capstone。禁止 -O。复核重新解析 ELF、RAM、指令轨迹与串口记录，检查输入清单。历史 96 B 对照直接核验 N26 固定的证据。复核不重新启动目标机。

## 重新执行实验

建议在独立副本中运行，先保留旧结果、审查回执和授权表的备份。使用空的 target 和全新安装路径 $HOME/N27-unified，准备 PowerShell 7、Rust 1.82、nightly-2025-02-01 Miri、离线依赖、ARM QEMU 及跟踪插件、IA-32 v86。逐条执行，失败即停。prepare 从旧驱动生成独立测试路径，保留 N26 历史结果。Python 只负责实验与核验。下游由 Cargo 原生构建。

```powershell
$env:PYTHONUTF8=1
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
python -B tools/n27/prepare.py
pwsh -NoProfile -File target/n27run/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File target/n27run/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File target/n27run/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File target/n27run/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
python -B target/n27run/review.py
pwsh -NoProfile -File target/n27run/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File target/n27run/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
foreach ($a in 'arm','ia32') {
    foreach ($k in 'ir','markers','exclude','matrix') {
        python -B "target/n27run/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    foreach ($k in 'inline','cut','more','layout') {
        python -B "target/n27run/p-$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    python -B target/n27run/edge.py $a
    if ($LASTEXITCODE) { throw $a }
    python -B target/n27run/prune.py $a
    if ($LASTEXITCODE) { throw $a }
}
python -B target/n27run/p-trace.py
pwsh -NoProfile -File target/n27run/probe.ps1
python -B target/n27run/downstream.py
pwsh -NoProfile -File target/n27run/p-test.ps1
python -B target/n27run/p-reject.py
pwsh -NoProfile -File target/n27run/test.ps1
python -B target/n27run/privacy.py
python -B target/n27run/alarm.py
pwsh -NoProfile -File tools/n27/test.ps1
python -B tools/n27/mixed.py
python -B tools/n27/trace.py
python -B tools/n27/check.py --record
python -B tools/n27/check.py
```

## 新增证据

- probe/events.bin 是第五轮 external-4/fifth/out/events 原始字节，随机种子 20261227，每行四字节依次为槽、操作、参数、预期返回。check 固定 SHA-256。完整压力流在主机运行，有限前缀与交错在 Miri 复跑。
- mixed 在仓库外临时目录导出工程，node/system.rs 为启动入口，client/src/lib.rs 选择四种关系。默认不带日志，Cargo --features log 接入 writer。两种配置各有独立的 UART 输入与预期输出，主机和 Miri 直接读取 client/*.bin。每个请求四字节，收到四字节回复后再发下一条。
- mixed/records.json 记录导出内容摘要、各架构回复判据、镜像和扰动摘要。ARM 水位复核还需要同名 .ram.gz，trace 使用相同 ELF 再运行一次并保存活动栈轨迹。实验方法和限制见[报告](../../docs/open-assembly/N27.md)。
