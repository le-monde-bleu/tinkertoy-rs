# N28 实验复现

在完整 Git 工作树根目录执行。只读复核用 `python -B tools/n28/check.py`，不要加 -O。使用 [N27 环境](../n27/README.md)，还需 rustc、[N27 提交](https://github.com/le-monde-bleu/tinkertoy-rs/commit/0b4f664ac7f96bed24e67236d6c36f290becb1a9) 以及仓库内的 results/resource-lab。无需原始 ZIP。切换编译器版本应重新评估证据。

## 全量重跑

在独立检出、空 target 和未占用的 $HOME/N28-unified 中运行。备份现有结果及授权表，逐行执行，任一步失败即停。实验会生成审查回执，不要将新结果写回 N27。

```powershell
$env:PYTHONUTF8=1
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL=0
cargo build --frozen --manifest-path tools/n22/probe/Cargo.toml
python -B tools/n28/prepare.py
pwsh -NoProfile -File target/n28run/jobs.ps1 root,req,ready,checker,isolate,station,routes,life,thermal,arm,ia32,limits
pwsh -NoProfile -File target/n28run/jobs.ps1 install,fieldarm,fieldia32,outer
pwsh -NoProfile -File target/n28run/jobs.ps1 relay,relayarm,relayia32,prior,level,windows,levelarm,levelia32,controlsarm,controlsia32
pwsh -NoProfile -File target/n28run/jobs.ps1 contracts,fullarm,fullia32,reviewarm,reviewia32
python -B target/n28run/review.py
pwsh -NoProfile -File target/n28run/jobs.ps1 pin,runarm,runia32,stack,driftarm,bindarm,driftia32,bindia32
pwsh -NoProfile -File target/n28run/jobs.ps1 appsarm,appsia32,recipesarm,recipesia32,defaultsarm,defaultsia32,trace,stress
foreach ($a in 'arm','ia32') {
    foreach ($k in 'ir','markers','exclude','matrix') {
        python -B "target/n28run/$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    foreach ($k in 'inline','cut','more','layout') {
        python -B "target/n28run/p-$k.py" $a
        if ($LASTEXITCODE) { throw $k }
    }
    python -B target/n28run/edge.py $a
    if ($LASTEXITCODE) { throw $a }
    python -B target/n28run/prune.py $a
    if ($LASTEXITCODE) { throw $a }
}
python -B target/n28run/p-trace.py
pwsh -NoProfile -File target/n28run/probe.ps1
python -B target/n28run/downstream.py
pwsh -NoProfile -File target/n28run/p-test.ps1
python -B target/n28run/p-reject.py
pwsh -NoProfile -File target/n28run/test.ps1
python -B target/n28run/privacy.py
python -B target/n28run/alarm.py
pwsh -NoProfile -File target/n28run/new-test.ps1
python -B target/n28run/new-mixed.py
python -B target/n28run/new-trace.py
python -B tools/n28/experiment28.py
python -B tools/n28/negative.py
python -B tools/n28/time28.py
python -B tools/n28/controls.py
python -B tools/n28/registry28.py
python -B tools/n28/check.py --record
python -B tools/n28/check.py
```

## 入口

- lab 是隔离实验模板。experiment28.py 只在 target/swaps28 副本中接入 tools/resource-lab 的模型，复制后再编译。每次替换都从同一基线开始，每个变异结束还原对应文件。negative.py、controls.py 和 time28.py 使用各自独立目录。系统自身的组装仍使用 Cargo。
- swaps.json 记录合法替换及七项内部变异。negative.json 将故障放在实际替换路径，保存相对基线差异。两者的 us 都是子进程墙钟微秒，含启动与测试器成本。timings.json 是六种合法替换分别预热后轮换三种执行顺序的对照。保留原始单次数据，不据单次异常值估计收益。
- registry28.py 调用与 host/contract-check 相同的 graph.rs，针对固定输入和预登记改动检查传递依赖。假定登记和历史证据可信。未改动产品省略权限。工具独立于内核构建。
- central/src 的 app、base、gate、epoch 四份文件取自用户提供的第五轮 Q/8，保留原实现。lab/src/strong.rs 另写了封闭单槽 Gate，用于等价子集。其历史输出中的 Q+ 字段只表示这个单槽 Gate 的主机大小，不对应 Q/8 的池或目标镜像。详见[报告](../../docs/open-assembly/N28.md)。
