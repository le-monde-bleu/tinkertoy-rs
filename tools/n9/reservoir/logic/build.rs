#![forbid(unsafe_code)]
include!("link.rs");
fn main() {
    println!("cargo:rerun-if-changed=link.rs");
    println!("cargo:rerun-if-changed=build.rs");
    let target = std::env::var("TARGET").unwrap();
    let id = match target.as_str() {
        "thumbv7m-none-eabi" => 1,
        "i686-unknown-linux-gnu" => 2,
        _ if target == std::env::var("HOST").unwrap() => 0,
        _ => panic!("unsupported target"),
    };
    let edges = describe(id);
    let out = std::path::PathBuf::from(std::env::var_os("OUT_DIR").unwrap());
    std::fs::write(
        out.join("observed.rs"),
        format!("const OBSERVED:[[u8;3];2]={edges:?};"),
    )
    .unwrap();
    println!("cargo:warning=N9 full {target} {edges:?}");
}
