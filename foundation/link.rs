//! Referenced by the downstream manifest. No generated Rust or package registry.
#![forbid(unsafe_code)]
use std::{env, path::Path};

pub fn main() {
    println!("cargo:rerun-if-changed=Cargo.toml");
    println!("cargo:rustc-check-cfg=cfg(tt_open)");
    if env::var_os("CARGO_FEATURE_BOOT").is_none() {
        return;
    }
    let (script, flags) = match env::var("TARGET").unwrap().as_str() {
        "thumbv7m-none-eabi" => (include_str!("arm/board.ld"), "--cfg=tt_board_arm"),
        "i686-unknown-linux-gnu" => (include_str!("ia32/link.ld"), "--cfg=tt_board_ia32 -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld"),
        _ => panic!("unsupported startup target"),
    };
    assert_eq!(
        env::var("CARGO_ENCODED_RUSTFLAGS").unwrap(),
        flags.replace(' ', "\x1f"),
        "invalid board flags"
    );
    // file!() can be workspace-relative while Cargo runs us in the package.
    let linker = Path::new(&env::var_os("OUT_DIR").unwrap()).join("machine.ld");
    std::fs::write(&linker, script).unwrap();
    println!("cargo:rustc-link-arg=-T{}", linker.display());
    println!("cargo:rustc-cfg=tt_open");
}
