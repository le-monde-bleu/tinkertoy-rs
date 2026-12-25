#![forbid(unsafe_code)]
mod graph;
pub mod impact;
pub mod policy;
use sha2::{Digest, Sha256};
use std::{env, fs, path::Path, process::Command};
pub fn digest(data: &[u8]) -> String {
    format!("{:x}", Sha256::digest(data))
}
const INPUTS:&str="Cargo.toml board.ld src apps/lifecycle apps/sampler apps/edge components/control components/resource-guards systems/common systems/lifecycle systems/checked-lifecycle systems/checked-edge systems/checked-sampler systems/staging platforms/arm/board platforms/ia32 platforms/shared host/contract-check/src host/contract-check/Cargo.lock host/contract-check/Cargo.toml host/contract-check/.cargo";
fn collect(p: &Path, list: &mut Vec<String>) {
    assert!(!p.is_symlink(), "symlink {}", p.display());
    if p.is_dir() {
        for item in fs::read_dir(p).unwrap() {
            let f = item.unwrap();
            if f.file_name() != "target" {
                collect(&f.path(), list)
            }
        }
    } else {
        list.push(p.to_str().unwrap().replace('\\', "/"))
    }
}
pub fn scope(watch: bool) -> String {
    sources(INPUTS,watch)
}
pub fn sources(inputs: &str, watch: bool) -> String {
    let mut names = vec![];
    for dir in inputs.split_whitespace() {
        if watch {
            println!(
                "cargo:rerun-if-changed={}",
                env::current_dir().unwrap().join(dir).display()
            );
        }
        collect(Path::new(dir), &mut names);
    }
    names.sort();
    let mut sum = Sha256::new();
    let version = Command::new(env::var_os("RUSTC").unwrap_or_else(|| "rustc".into()))
        .arg("-Vv")
        .output()
        .unwrap();
    assert!(version.status.success());
    sum.update(version.stdout);
    for file in names {
        let bytes = fs::read(&file).unwrap();
        let hash = match std::str::from_utf8(&bytes) {
            Ok(text) => digest(text.replace("\r\n", "\n").as_bytes()),
            Err(_) => digest(&bytes),
        };
        sum.update(format!("{hash} {file}\n"));
    }
    format!("{:x}", sum.finalize())
}
fn authorized(data: &str, current: &str, target: &str, pair: &str) -> bool {
    let mut rows = data.lines();
    assert_eq!(rows.next(), Some(current), "stale source or toolchain");
    let mut seen = std::collections::BTreeSet::new();
    for line in rows {
        let v: Vec<_> = line.split_whitespace().collect();
        assert!(
            v.len() == 4
                && matches!(v[0], "thumbv7m-none-eabi" | "i686-unknown-linux-gnu")
                && policy::PAIRS.contains(&v[1])
                && v[2..]
                    .iter()
                    .all(|h| h.len() == 64 && h.bytes().all(|c| c.is_ascii_hexdigit()))
                && seen.insert((v[0], v[1])),
            "invalid evidence"
        );
    }
    seen.contains(&(target, pair))
}
pub fn board() -> (&'static str, String) {
    let target = env::var("TARGET").unwrap();
    let (arch,flags)=match target.as_str(){
 "thumbv7m-none-eabi"=>("arm","--cfg=tt_board_arm"),
 "i686-unknown-linux-gnu"=>("ia32","--cfg=tt_board_ia32 -Crelocation-model=static -Ctarget-feature=-sse,-sse2 -Clinker=rust-lld -Clinker-flavor=ld.lld"),
 _=>panic!("target")
 };
    assert_eq!(
        env::var("CARGO_ENCODED_RUSTFLAGS").unwrap(),
        flags.replace(' ', "\x1f"),
        "unexpected flags"
    );
    (arch, target)
}
pub fn build() {
    let dir = env::current_dir().unwrap();
    let pkg = env::var("CARGO_PKG_NAME").unwrap();
    let role = pkg.strip_prefix("image-").unwrap();
    assert_eq!(
        dir.file_name().unwrap().to_str().unwrap(),
        format!("checked-{role}")
    );
    env::set_current_dir(dir.parent().unwrap().parent().unwrap()).unwrap();
    let (arch,target)=board();
    let values: Vec<_> = env::vars()
        .filter_map(|(k, _)| {
            k.strip_prefix("CARGO_FEATURE_")
                .map(|x| x.to_lowercase().replace('_', "-"))
        })
        .collect();
    let features: Vec<_> = values.iter().map(String::as_str).collect();
    let pin = "host/contract-check/evidence.tsv";
    println!(
        "cargo:rerun-if-changed={}",
        env::current_dir().unwrap().join(pin).display()
    );
    let valid = authorized(
        &fs::read_to_string(pin).unwrap(),
        &scope(true),
        &target,
        &policy::pair(&features),
    );
    let report = policy::decide(arch, role, &features, valid);
    println!("cargo:rustc-cfg=n6_checked");
    for line in report.lines() {
        let fields: Vec<_> = line.split(',').collect();
        if fields[3] == "omit" {
            println!("cargo:rustc-cfg=n6_omit_{}", fields[0]);
        }
    }
    fs::write(
        Path::new(&env::var_os("OUT_DIR").unwrap()).join("decisions.csv"),
        report,
    )
    .unwrap();
}
#[test]
#[should_panic(expected = "stale")]
fn stale() {
    authorized("old", "new", "", "");
}
#[test]
fn target_bound() {
    let s = format!(
        "v\nthumbv7m-none-eabi lazy-buddy {} {}",
        "b".repeat(64),
        "a".repeat(64)
    );
    assert!(!authorized(&s, "v", "i686-unknown-linux-gnu", "lazy-buddy"));
    assert!(authorized(&s, "v", "thumbv7m-none-eabi", "lazy-buddy"));
}
