//! Host-only binding for a single fresh, serialized two-slot ready domain.
#![forbid(unsafe_code)]
use contract_check::{board, digest, policy::keep, sources};
use std::{env, fs, path::Path};

const INPUTS: &str = "Cargo.toml board.ld src assembly platforms/arm/board platforms/ia32
components/control components/resource-guards components/dispatch components/protection
examples/n12/level/application/src/level.rs examples/n13/level/application/src examples/n14/level
host/contract-check/src host/contract-check/open.rs host/contract-check/Cargo.toml
host/contract-check/Cargo.lock host/contract-check/vendor";
const PIN: &str = "host/contract-check/open.tsv";

fn main() {
    let (_, target) = board();
    assert_eq!(env::var("PROFILE").unwrap(), "release");
    assert_eq!(env::var("OPT_LEVEL").unwrap(), "s");
    let on = |key: &str| env::var_os(format!("CARGO_FEATURE_{key}")).is_some();
    let modes = ["FULL", "AUTO", "MANUAL"];
    assert!(on("BOUND") && modes.iter().filter(|m| on(m)).count() <= 1, "invalid mode");
    assert!(!on("READY") || on("MANUAL"), "unexpected manual set");
    let selected = ["auto", "manual", "ready"];
    let features: Vec<_> = selected.into_iter().filter(|k| on(&k.to_uppercase())).collect();
    env::set_current_dir("../../../..").unwrap();
    let queue = "Linked<2,4>";
    let edge = format!("boot/0:Multi->fresh/{queue}:fifo:rr:v1");
    // Directory mtimes alone miss removed or backdated inputs on a warm build.
    // Cargo 1.82 reruns when a watched path is absent. Never create this marker.
    let dest = env::var_os("OUT_DIR").unwrap();
    let out = Path::new(&dest);
    let marker = out.join("revalidate.always");
    assert!(!marker.exists());
    println!("cargo:rerun-if-changed={}", marker.display());
    let scope = sources(INPUTS, false);
    let key = digest(format!("{edge} {target} {scope}").as_bytes());
    let receipt = format!("host/contract-check/review/{target}.txt");
    let record = fs::read_to_string(&receipt).unwrap_or_default().replace("\r\n", "\n");
    let approved = format!("{target} {key} {}", digest(record.as_bytes()));
    let evidence = fs::read_to_string(PIN).unwrap_or_default();
    let mut rows = evidence.lines().filter(|l| l.split_whitespace().next() == Some(&target));
    let proved = record.lines().next() == Some(key.as_str())
        && rows.next() == Some(&*approved)
        && rows.next().is_none();
    let guarded = keep("ready", &features, proved);
    let (ty, init) = if guarded {
        (format!("tt_resource_guards::CheckedReady<{queue},2,4>"),
         "tt_resource_guards::CheckedReady::new(Linked::default())")
    } else {
        (queue.to_owned(), "Linked::default()")
    };
    let reason = if !proved { "unmatched" } else if guarded { "explicit" } else { "reviewed" };
    let action = if guarded { "keep" } else { "omit" };
    let report = format!("{target} {key} {scope} {edge} ready={action}:{reason} \
        book=keep:unproved frame=keep:port retire=keep:live delivery=keep:async");
    fs::write(out.join("decision.txt"), report).unwrap();
    let binding = format!(r#"
pub type Domain<B> = Machine<B, {ty}>;
impl<B: Book> Domain<B> {{
    pub fn new(book: B, limit: usize, _prototype: {queue}) -> Option<Self> {{
        Self::create(book, limit, {init})
    }}
}}
"#);
    fs::write(out.join("binding.rs"), binding).unwrap();
}
