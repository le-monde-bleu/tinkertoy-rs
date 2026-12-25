// Only for the archived board adapters. New applications use assembly/link.rs.
pub fn bind(bindings: &[&str]) {
    let (script, flags) = match std::env::var("TARGET").unwrap().as_str() {
        "thumbv7m-none-eabi" => ("board.ld", "--cfg=tt_board_arm"),
        "i686-unknown-linux-gnu" => ("platforms/ia32/link.ld", "--cfg=tt_board_ia32 -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld"),
        _ => panic!("unsupported startup target"),
    };
    let args = std::env::var("CARGO_ENCODED_RUSTFLAGS").unwrap();
    assert_eq!(args, flags.replace(' ', "\x1f"));
    let dir = std::env::current_dir().unwrap();
    let path = dir.join("../../..").join(script);
    println!("cargo:rerun-if-changed={}", path.display());
    println!("cargo:rustc-link-arg=-T{}", path.display());
    for flag in bindings {
        println!("cargo:rustc-cfg={flag}");
    }
}
