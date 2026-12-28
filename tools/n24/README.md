# N24 复核与重测

在含历史的 Windows 检出根目录运行 `python -B tools/n24/check.py`，不要使用 -O。它会在 target 下生成驱动并复核[归档](../../results/open-assembly/n24/)，不会启动目标机。N23 没有改变生产源码，资源比较直接取 N22 的 after。旧版完整校验请在 1cc5ddaf 的独立检出中进行。

## 重新采集

使用独立工作树和 PowerShell 7，保留旧结果及审查回执的只读备份。按 [N22 环境](../n22/README.md) 配置 Rust 1.82、nightly-2025-02-01 Miri、ARM QEMU 及跟踪插件、IA-32 v86，提前准备离线依赖。使用空构建目录和未占用的 $HOME/N24-unified。逐行运行，任何失败均停止。review.py 后先检查全保护候选的历史、现场和绑定再 pin，后者会写入本检出的审查回执。

```powershell
$env:PYTHONUTF8=1
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
python -B tools/n24/prepare.py
pwsh -NoProfile -File target/n24run/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File target/n24run/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File target/n24run/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File target/n24run/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
python -B target/n24run/review.py
pwsh -NoProfile -File target/n24run/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File target/n24run/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
foreach ($a in 'arm','ia32') {
    foreach ($k in 'ir','markers','exclude','matrix') {
        python -B "target/n24run/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    python -B tools/n24/paired.py $a
    if ($LASTEXITCODE) { throw $a }
}
python -B tools/n24/messages.py
python -B tools/n24/thermal.py
pwsh -NoProfile -File tools/n24/probe.ps1
python -B tools/n24/downstream.py
python -B tools/n24/check.py --record
python -B tools/n24/check.py
```

保留所有工作副本、日志及安装目录到记录完成。同一架构的扰动实验必须串行。paired 使用同一绝对路径分次重建两版，messages 只在副本中改变断言中的局部变量名。thermal 保存两版交替重测，串口时序可能影响峰值。downstream 在仓库外复制所需依赖和配方，测试真实入口以及仅用于预演特性合并的下游冲突。miri-total.json 统计执行次数。详细边界见 [N24 报告](../../docs/open-assembly/N24.md)。
