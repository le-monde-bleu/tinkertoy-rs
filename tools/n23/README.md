# N23 复核与重建

[报告](../../docs/open-assembly/N23.md) · [归档](../../results/open-assembly/n23)

从仓库根目录运行。使用带 Git 历史的 N23 检出、PowerShell 7、Windows Rust 1.82 和 [N22 实验环境](../n22/README.md)。Python 需要能加载仓库原有的 ELF 依赖，沿用 tools/n10/boot.py 的 N9_EMU 配置。禁止 -O。

## 只读复核

```powershell
$env:PYTHONUTF8='1'
python -B tools/n23/freeze.py
```

检查结果目录摘要、Git 基线、历史源码锚点、配置清单、原始 N22 压缩 ELF、运行回执、Sampler 与 Edge 的协议预期及补充实验轨迹。无需侧边栏 ZIP、已有编译缓存或本轮临时目录。不会重新执行目标机或 Miri。单独重跑主机用例可用 `cargo test --frozen --manifest-path tools/n23/probe/Cargo.toml --target-dir target/host23 --lib -- --test-threads=1`。

## 完整现场重建

在原绝对路径和原换行设置的独立环境执行。先确认 target/n23、rebuild23-*、aligned23-*、arch23*-arm、n4-n23-* 处于空缺状态。驱动由 tools/n21/apps.py 重定向到隔离目录，沿用 N22 的应用选择、编译和运行判据。默认装配以空 features 为准，不用文件名后缀反推开关。aligned.py 会检查 target/defaults22-{arm,ia32}/source 与当前源码副本逐文件相同（排除 cargo-home），若缺失则新建。各次使用新目标缓存。

```powershell
$env:PYTHONUTF8='1'
$env:CARGO_NET_OFFLINE='true'
$env:CARGO_INCREMENTAL='0'
python -B tools/n23/build.py
python -B tools/n23/aligned.py
python -B tools/n23/sidebar.py '../Tinkertoy-第1至6轮实验完整归档.zip'
python -B tools/n23/freeze.py --record
```

每行非零退出即停止。sidebar.py 可省略，此时只测两批各 16 个镜像。若运行则先验证整个 ZIP 与固定摘要相符，逐文件对照 N21，仅在 target/n23 下还原 F 和 R 源文件。不要直接执行压缩包内的测试脚本。--record 将新结果写入 target/n23/capture 并核对同路径 ELF 与历史值，不覆盖已归档结果。relations.csv 是人工审计输入，integrity.json 是归档时其余文件的 SHA-256 清单。重建不自动更新二者。

目录迁移可能导致等功能镜像无法通过逐字节断言。此时应保留差异并在同一路径重测两端。不要直接修改归档的预期。Edge 记录中的 us 属主机计时，跨次不要求相等。告警帧仍由原判据核验。
