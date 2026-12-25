# Pipeline 独立系统包

从本目录执行。需要 Rust 1.82.0 对应的 Cargo、两个目标的 core、rust-lld 及宿主 Rust 链接环境。Windows MSVC 需要可用的 Visual Studio 链接器和 Windows SDK。已安装目标后支持离线构建。

```powershell
cargo build --frozen --release --target thumbv7m-none-eabi
cargo build --frozen --release --target i686-unknown-linux-gnu
```

产物为 target/对应三元组/release/pipeline。ARM 对应 LM3S811，IA-32 使用 i686 的 core 和独立 Multiboot 入口，不依赖 Linux 运行时。目标未安装时，可先执行 `rustup target add thumbv7m-none-eabi i686-unknown-linux-gnu`。

[系统配方](src/system.rs)指定类型，[Cargo.toml](Cargo.toml)声明本地依赖。构建不读取 system.toml、ASSEMBLY 和 Python SDK。保留仓库相对布局，不能只复制本目录。请从本目录启动 Cargo，避免从仓库根目录用 --manifest-path 漏掉 [.cargo/config.toml](.cargo/config.toml)，并清除覆盖目标选项的 RUSTFLAGS。无需启动 PowerShell 实验脚本。

默认使用 sparse、fixed、scan、circular、bitmap。可任意组合 `--features dense,dynamic,multi,shift,slots` 中的开关，每个开关只替换对应的一个选择。

[N3 构建、外部队列及资源对照](../../docs/native/N3.md) · [N2 历史基线](../../docs/native/N2.md)
