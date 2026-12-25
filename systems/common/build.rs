//! Only target and linker setup. Application and component selection live in Rust.
use std::{env, path::PathBuf};

pub fn main() {
    println!("cargo:rustc-check-cfg=cfg(tt_open)");
    for f in ["n6_checked","n6_omit_book","n6_omit_ready"] { println!("cargo:rustc-check-cfg=cfg({f})"); }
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

    // Only the image crate receives this role. The port gates IRQs and
    // the idle instruction on it. Component selection stays in system.rs.
    let name = env::var("CARGO_PKG_NAME").unwrap();
    let role = name.strip_prefix("image-").expect("expected image-<role>");
    assert!(matches!(
        role,
        "pipeline" | "monitor" | "actuator" | "lifecycle" | "sampler" | "edge"
    ));
    println!("cargo:rustc-cfg={role}");
    if matches!(role, "sampler" | "edge") {
        println!("cargo:rustc-cfg=app_{role}");
        println!("cargo:rustc-cfg=route_interaction");
        println!("cargo:rustc-check-cfg=cfg(feature, values(\"one-shot\",\"draining\",\"single-peer\",\"drain-peer\",\"private\",\"one-buffer\"))");
        for (flag, feature, default_on) in [
            ("edge_dual", "ONE_CLIENT", true),
            ("edge_preempt", "COOPERATIVE", true),
            ("edge_shift", "SHIFT", false),
            ("edge_external", "EXTERNAL", false),
        ] {
            println!("cargo:rustc-check-cfg=cfg({flag})");
            if role == "edge"
                && (env::var_os(format!("CARGO_FEATURE_{feature}")).is_some() != default_on)
            {
                println!("cargo:rustc-cfg={flag}");
            }
        }
    }
    println!("cargo:rustc-check-cfg=cfg(heap_buddy)");
    println!("cargo:rustc-check-cfg=cfg(feature, values(\"parent-kill\"))");
    if role == "lifecycle" && env::var_os("CARGO_FEATURE_BUDDY_HEAP").is_some() {
        println!("cargo:rustc-cfg=heap_buddy");
    }
    if env::var_os("CARGO_FEATURE_FIXED").is_some() {
        assert_eq!(role, "actuator", "Monitor needs a replaceable reader");
        assert!(
            env::var_os("CARGO_FEATURE_REPLACE").is_none(),
            "choose one registry"
        );
        println!("cargo:rustc-cfg=route_fixed");
    } else if env::var_os("CARGO_FEATURE_REPLACE").is_some() {
        println!("cargo:rustc-cfg=route_replace");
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
