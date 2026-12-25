//! Only target and linker setup. Application and component selection live in Rust.
use std::{env, path::PathBuf};

fn main() {
    let target = env::var("TARGET").unwrap();
    let (script, required): (_, &[&str]) = match target.as_str() {
        "thumbv7m-none-eabi" => ("board.ld", &["--cfg=tt_board_arm"]),
        "i686-unknown-linux-gnu" => (
            "platforms/ia32/link.ld",
            &[
                "--cfg=tt_board_ia32",
                "-Crelocation-model=static",
                "-Ctarget-feature=-sse,-sse2",
                "-Clinker=rust-lld",
                "-Clinker-flavor=ld.lld",
            ],
        ),
        _ => panic!("unsupported bare-metal target: {target}"),
    };
    let flags = env::var("CARGO_ENCODED_RUSTFLAGS").unwrap();
    assert!(
        required
            .iter()
            .all(|f| flags.split('\x1f').any(|arg| arg == *f)),
        "missing board flags: run Cargo from the system package without RUSTFLAGS overrides"
    );
    let package = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap());
    let path = package.parent().unwrap().parent().unwrap().join(script);
    assert!(path.is_file(), "missing linker script {}", path.display());
    println!("cargo:rerun-if-changed={}", path.display());
    println!("cargo:rerun-if-changed=.cargo/config.toml");
    println!("cargo:rustc-link-arg=-T{}", path.display());

    // The i386 port gates its idle instruction on the image role.
    if target == "i686-unknown-linux-gnu" && env::var("CARGO_PKG_NAME").unwrap() == "image-pipeline"
    {
        println!("cargo:rustc-cfg=pipeline");
    }
    for flag in [
        "app_monitor",
        "app_actuator",
        "app_gateway",
        "monitor",
        "sampler",
        "thermal",
        "actuator",
        "pipeline",
        "app_edge",
        "app_sampler",
        "app_thermal",
        "route_fixed",
        "route_replace",
        "route_test",
        "route_interaction",
        "dynamic",
        "edge",
        "gateway",
        "lifecycle",
    ] {
        println!("cargo:rustc-check-cfg=cfg({flag})");
    }
    println!("cargo:rustc-check-cfg=cfg(feature, values(\"alloc\", \"ram-vectors\", \"print-probe\", \"stack-exp\"))");
}
