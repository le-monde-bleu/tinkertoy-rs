# N25 复核与重测

在包含 N24 提交及历史结果的检出根目录执行 `python -B tools/n25/check.py`。不要使用 -O。程序在 target 生成驱动，复核已保存的回执、ELF、轨迹、对照数据与文件摘要，不重新启动目标机。

## 独立重测

沿用 [N24 环境](../n24/README.md) 和 PowerShell 7，预装工具链、离线依赖、Miri、QEMU 跟踪插件及 v86。保留唯一原始结果及授权表备份。使用独立工作树、空的测试目录和未占用的 $HOME/N25-unified，逐行执行，出现非零退出即停止。review.py 先将全保护候选与 N24 两平台历史、绑定和现场比较，核对后再执行 pin。pin 会更新本检出的审查回执。

```powershell
$env:PYTHONUTF8=1
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
python -B tools/n25/prepare.py
pwsh -NoProfile -File target/n25run/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File target/n25run/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File target/n25run/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File target/n25run/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
python -B target/n25run/review.py
pwsh -NoProfile -File target/n25run/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File target/n25run/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
foreach ($a in 'arm','ia32') {
    foreach ($k in 'ir','markers','exclude','matrix') {
        python -B "target/n25run/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    foreach ($k in 'inline','cut','more','layout') {
        python -B "tools/n25/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
}
python -B tools/n25/trace.py
pwsh -NoProfile -File target/n25run/probe.ps1
python -B target/n25run/downstream.py
pwsh -NoProfile -File tools/n25/test.ps1
python -B tools/n25/reject.py
python -B tools/n25/check.py --record
python -B tools/n25/check.py
```

## 数据与顺序

- prepare 重用历史回归脚本，路径重定向至 N25，应用与内核构建本身不依赖这些 Python 脚本。保留 target、安装目录与退出日志直至 --record 完成。不要并行写同一份副本。
- apps 生成 Channel 的 final25 副本。inline 在等长 light25 路径中使用同一运行判据。匹配键为架构和五个开关的位掩码，case 文件编号与位掩码不相同。cut 在 light25 副本中扰动 Channel、票据与 Ring，finally 还原。trace 复测矩阵的两份 ARM 基础配方。
- more 生成独立插桩 IR 和 black_box 输入对照。layout 在 more 的 blind25 副本中运行目标类型尺寸探针。两种诊断均不替换正式测量镜像。
- [归档](../../results/open-assembly/n25/) 的 applications、defaults、comparison、station-comparison 和 scope 对比 N24 与 N25。pipeline.json 同版本逐配方对比 Channel 与 Inline。stage-sites 保存标记，cut 保存逐节摘要与正对照，matched 保存 ARM 原始轨迹，inline-arm 和 inline-ia32 保存压缩 ELF。跨路径、跨编译器不要直接比较哈希。
