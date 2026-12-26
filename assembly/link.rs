//! Referenced by the downstream manifest. No generated Rust or package registry.
#![forbid(unsafe_code)]
use std::{env, path::Path};

pub fn main() {
    let (script, flags) = match env::var("TARGET").unwrap().as_str() {
        "thumbv7m-none-eabi" => ("board.ld", "--cfg=tt_board_arm"),
        "i686-unknown-linux-gnu" => ("platforms/ia32/link.ld", "--cfg=tt_board_ia32 -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld"),
        _ => panic!("unsupported startup target"),
    };
    assert_eq!(
        env::var("CARGO_ENCODED_RUSTFLAGS").unwrap(),
        flags.replace(' ', "\x1f"),
        "invalid board flags"
    );
    let linker = Path::new(file!()).parent().unwrap().join("..").join(script);
    assert!(linker.is_file(), "missing linker script");
    println!("cargo:rerun-if-changed={}", file!());
    println!("cargo:rerun-if-changed={}", linker.display());
    println!("cargo:rustc-link-arg=-T{}", linker.display());
    println!("cargo:rustc-check-cfg=cfg(tt_open)");
    println!("cargo:rustc-cfg=tt_open");
}
