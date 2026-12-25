//! Only target and linker setup. Application and component selection live in Rust.
use std::{env, path::PathBuf};

fn main() {
    println!("cargo:rustc-check-cfg=cfg(tt_open)");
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
    let field = env::var_os("CARGO_FEATURE_METER").is_some();
    let event = env::var_os("CARGO_FEATURE_EVENT").is_some();
    assert!(!(field && event), "conflicting extension roles");
    let root = if field || event {
        package.join("../kit")
    } else {
        package.parent().unwrap().parent().unwrap().to_owned()
    };
    let path = root.join(script);
    assert!(path.is_file(), "missing linker script {}", path.display());
    println!("cargo:rerun-if-changed={}", path.display());
    println!("cargo:rerun-if-changed=.cargo/config.toml");
    println!("cargo:rustc-link-arg=-T{}", path.display());

    if env::var_os("CARGO_FEATURE_PRUNE").is_some() {
        panic!("unregistered provider cannot request omission");
    }
    let role = match env::var("CARGO_PKG_NAME").unwrap().as_str() {
        _ if field => "pipeline",
        _ if event => {
            assert!(
                env::var_os("CARGO_FEATURE_FULL").is_none(),
                "no resource contract for event scheduler"
            );
            println!("cargo:rustc-cfg=route_fixed");
            "thermal"
        }
        "image-thermal" => {
            assert!(
                env::var_os("CARGO_FEATURE_FULL").is_none(),
                "no resource contract for event scheduler"
            );
            println!("cargo:rustc-cfg=route_fixed");
            "thermal"
        }
        "image-gateway" => "gateway",
        _ => panic!("unknown role"),
    };
    println!("cargo:rustc-cfg={role}");
    if role != "pipeline" {
        println!("cargo:rustc-cfg=app_{role}");
    }
    for flag in "app_sampler thermal gateway monitor actuator pipeline edge app_monitor app_actuator app_thermal app_gateway app_edge route_fixed route_replace route_interaction route_test dynamic sampler lifecycle heap_buddy edge_preempt edge_dual".split_whitespace(){
        println!("cargo:rustc-check-cfg=cfg({flag})");
    }
    println!(
        r#"cargo:rustc-check-cfg=cfg(feature, values("alloc","ram-vectors","print-probe","stack-exp"))"#
    );
}
