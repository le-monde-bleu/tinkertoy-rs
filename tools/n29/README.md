# N29 裁剪归因复现

沿用 [N28 环境](../n28/README.md)，需要完整 Git 历史含 e1a74cb、N22 和 N28 归档。仅复核使用 python -B tools/n29/check.py，不使用 -O。实验工具不参与系统组装。

在独立检出、空 target、未占用的 $HOME/N29-unified 中逐行执行，任一步失败即停。重跑前备份 N29 记录和审查回执。使用相同路径、工具链和编译参数复测字节数，换路径时应单列诊断字符串差异。

```powershell
$env:PYTHONUTF8=1
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
python -B tools/n29/prepare.py
pwsh -NoProfile -File target/n29run/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File target/n29run/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File target/n29run/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File target/n29run/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
python -B target/n29run/review.py
pwsh -NoProfile -File target/n29run/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File target/n29run/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
foreach ($a in 'arm','ia32') {
    foreach ($k in 'ir','markers','exclude','matrix') {
        python -B "target/n29run/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    foreach ($k in 'inline','cut','more','layout') {
        python -B "target/n29run/p-$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    python -B target/n29run/edge.py $a
    if ($LASTEXITCODE) { throw $a }
    python -B target/n29run/prune.py $a
    if ($LASTEXITCODE) { throw $a }
}
python -B target/n29run/p-trace.py
pwsh -NoProfile -File target/n29run/probe.ps1
python -B target/n29run/downstream.py
pwsh -NoProfile -File target/n29run/p-test.ps1
python -B target/n29run/p-reject.py
pwsh -NoProfile -File target/n29run/test.ps1
python -B target/n29run/privacy.py
python -B target/n29run/alarm.py
pwsh -NoProfile -File target/n29run/new-test.ps1
python -B target/n29run/new-mixed.py
python -B target/n29run/new-trace.py
python -B target/n29run/experiment28.py
python -B target/n29run/negative.py
python -B target/n29run/time28.py
python -B target/n29run/controls.py
python -B target/n29run/registry28.py
foreach ($a in 'arm','ia32') {
    foreach ($k in 'factors','rollback','relations','layout') {
        python -B "tools/n29/$k.py" $a
        if ($LASTEXITCODE) {throw $k}
    }
}
python -B tools/n29/traces.py
python -B tools/n29/paths.py
python -B tools/n29/check.py --record
python -B tools/n29/check.py
```

prepare.py 在 target 下重定位旧驱动并适配断言位置。factors 和 rollback 隔离生产改动与候选方案。relations 和 layout 在混合系统副本中做消融与对照，central.rs 和 packed.rs 只供实验。traces 采集 ARM 轨迹。paths 单独验证 IA-32 路径敏感性。check 生成或复核 module-map、series、attribution 和清单。见[实验报告](../../docs/open-assembly/N29.md)。
