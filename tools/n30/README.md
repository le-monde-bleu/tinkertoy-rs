# N30 独立验收

在当前分支根目录执行 `python -B tools/n30/check.py`。需要 Python 3.12、仓库既有的 .emu 和 capstone 依赖、N22 和 N29 归档。禁止 -O。脚本在内存中打开 rebuild.zip，校验清单，重算默认 ELF、活动栈、任务指令和矩阵。ZIP 内保留 N29 相对路径，以便在隔离检出中直接运行原有复核器。原始字节及工具版本见 start30.json、environment.json。只读复核不启动目标机。

## 从零复测

Windows PowerShell 7，保持原检出不动。另建与原检出同长度的同级路径，以减少路径字符串长度影响。需要 [N29 环境](../n29/README.md)、Git 历史和预先安装的两个 Rust 目标、nightly-2025-02-01 的 Miri 与 sysroot、Node、离线依赖。下列 $deps 指仅提供 .emu、target/ia32 和 target/xpack-qemu-arm-9.2.4-1 的工具链根目录。它们分别为 Python 解析器和模拟器依赖、v86 与 BIOS、ARM QEMU。不得复制其他 target 或应用构建物。使用空的 $HOME/N30-unified。请逐条执行，任何非预期错误即停。重测输出另存到 $output，避免覆盖固定归档。

```powershell
$lab = (Resolve-Path tools/n30).Path
$clean = Join-Path (Split-Path $PWD) 'tinkertoy-rs-n030'
$output = Join-Path $PWD 'target/rebuilt30'
git worktree add --detach $clean 8db54a309a64ec3ab369dae52263b545e5b34c43
Push-Location $clean
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
python -B "$lab/setup.py"
Copy-Item "$deps/.emu" -Destination .emu -Recurse
Copy-Item "$deps/target/ia32","$deps/target/xpack-qemu-arm-9.2.4-1" -Destination target -Recurse
New-Item -ItemType Directory target/trace
rustc --edition 2021 --crate-type cdylib -Cpanic=abort -O tools/trace_sp.rs -o target/trace/sp.dll
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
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
pwsh -NoProfile -File "$lab/recipes.ps1"
python -B "$lab/meter.py"
python -B -u target/check30.py --record *> target/record30.log
python -B -u target/check30.py *> target/replay30.log
# 固定归档使用同级的旧目录名 tinkertoy-rs-open 和新目录名 tinkertoy-rs-n030
foreach ($a in 'arm','ia32') {
    python -B "$lab/eol.py" $a "../tinkertoy-rs-open/target/defaults29-$a/source" "$lab/../../results/open-assembly/n30/rebuild.zip"
    if ($LASTEXITCODE) {throw $a}
}
python -B "$lab/package.py" $output
Pop-Location
```

setup.py 验证空 target 和 Git 状态，将工作树自带的旧归档移到 target/baseline29。在 target 中生成实验驱动，把外部目录重定向到 N30-unified。使用原 N29 的回归断言。package.py 校验 Git 版本、生产目录与两轮复核日志。若需对新的 ZIP 生成报告，在独立的验收分支检出副本中将其置于 results/open-assembly/n30/rebuild.zip，然后在该副本运行 check.py --record 和不带 --record 的复核。清理前确认归档已在隔离目录之外并复核通过。

## 计量

meter.py 只改写实验插件副本，按 xPSR 和 PSP 过滤为任务态指令。记录 SVC 入口的累计计数、任务上一条指令的 R0 和恢复时的 R0。按真实返回的命令逐条匹配，空轮询不进入控制窗口。Pipeline 使用首个任务指令至首次输出调用，Edge 取前八条会话命令，混合负载取全部命令。跨场景不直接比较总量。完整异常和 ACK 仍由原回归轨迹独立验证。实验机上曾并行调度独立组，复现命令按依赖串行列出，墙钟时间及中断到达可能变化。

换行与路径实验在历史驱动副本位置不存在时用归档中的换行清单重建该副本。仅使用与记录相同的绝对位置复核字节，其他位置请分开报告。工具不会覆盖已有历史副本的源码。
