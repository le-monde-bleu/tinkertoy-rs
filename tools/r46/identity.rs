//! Controlled experiment only: all dependencies are local, single-version, distinct crates.
//! No shared caches. Keep Cargo's output file names and replace its per-unit metadata hash.
#![forbid(unsafe_code)]
use std::process::{exit, Command};
fn main() {
    let mut it = std::env::args_os().skip(1);
    let compiler = it.next().unwrap();
    let mut args: Vec<_> = it.collect();
    let mut replaced = false;
    for i in 1..args.len() {
        if args[i - 1] == "-C" && args[i].to_string_lossy().starts_with("metadata=") {
            assert!(!replaced);
            args[i] = "metadata=r46_replay".into();
            replaced = true;
        }
    }
    if args.iter().any(|a| a == "--crate-name") && args.iter().any(|a| a == "--out-dir") {
        assert!(replaced, "unknown Cargo invocation");
    }
    let status = Command::new(compiler).args(args).status().unwrap();
    exit(status.code().unwrap_or(1));
}
