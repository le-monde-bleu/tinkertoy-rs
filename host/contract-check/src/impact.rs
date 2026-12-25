//! Evidence reuse for the fixed R35 validation units. No image guard is
//! disabled by this API. Callers must supply a trusted scope and prior keys.
use crate::{
    digest,
    graph::{leaves, Graph},
};
use std::collections::{BTreeMap as Map, BTreeSet as Set};
pub type Inputs = Map<String, String>;
const ROOTS:&str="queue storage control app capacity wire port revision interface toolchain channel_bug control_bug";
const GLOBAL: [&str; 3] = ["app", "interface", "toolchain"];
const UNITS: [(&str, &str); 7] = [
    ("fifo", "fifo"),
    ("pool", "pool"),
    ("protocol", "ready"),
    ("exhaustion", "exhaustion_test"),
    ("handoff", "commit"),
    ("channel", "device"),
    ("frame", "image"),
];
fn graph() -> Graph<'static> {
    Graph::from([
        ("issue", vec!["control", "revision", "control_bug"]),
        ("write", vec!["issue"]),
        ("cancel", vec!["issue"]),
        ("stop", vec!["write", "cancel"]),
        ("give", vec!["stop"]),
        ("fifo", vec!["queue"]),
        ("notice", vec!["write", "fifo"]),
        ("ready", vec!["give", "notice"]),
        ("buffer", vec!["storage", "capacity"]),
        ("pool", vec!["buffer"]),
        ("commit", vec!["ready", "pool"]),
        ("device", vec!["fifo", "wire", "channel_bug"]),
        ("image", vec!["port"]),
        ("exhaustion_test", vec!["give", "queue"]),
    ])
}
pub fn evaluate(
    a: &Inputs,
    b: &Inputs,
    scope: &str,
    proofs: &Inputs,
) -> Vec<(&'static str, String, String, String)> {
    let g = graph();
    let roots: Set<_> = ROOTS.split_whitespace().collect();
    let valid = |d: &Inputs| {
        !scope.is_empty()
            && d.len() == roots.len()
            && roots
                .iter()
                .all(|r| d.get(*r).is_some_and(|x| !x.is_empty()))
    };
    let fallback = !valid(a) || !valid(b) || GLOBAL.iter().any(|r| a.get(*r) != b.get(*r));
    UNITS
        .iter()
        .map(|&(unit, node)| {
            let deps: Vec<_> = leaves(node, &g, &roots).into_iter().collect();
            let diff: Vec<_> = deps
                .iter()
                .copied()
                .filter(|k| a.get(*k) != b.get(*k))
                .collect();
            let inputs: Vec<_> = deps
                .iter()
                .copied()
                .chain(GLOBAL)
                .map(|k| (k, b.get(k)))
                .collect();
            let key = if valid(b) {
                digest(format!("{:?}", (scope, unit, inputs)).as_bytes())
            } else {
                String::new()
            };
            let why = if !diff.is_empty() {
                diff.join("+")
            } else if fallback || proofs.get(unit) != Some(&key) {
                "fallback".into()
            } else {
                "reuse".into()
            };
            (unit, deps.join("+"), why, key)
        })
        .collect()
}
#[test]
fn stale_cache() {
    let a: Inputs = ROOTS
        .split_whitespace()
        .map(|x| (x.into(), "1".into()))
        .collect();
    let mut cache: Inputs = evaluate(&a, &a, "v", &Inputs::new())
        .into_iter()
        .map(|(u, _, _, k)| (u.to_string(), k))
        .collect();
    assert!(evaluate(&a, &a, "w", &cache)
        .iter()
        .all(|r| r.2 == "fallback"));
    for (u, _) in UNITS {
        let k = cache.remove(u).unwrap();
        for _ in 0..2 {
            assert_eq!(
                evaluate(&a, &a, "v", &cache)
                    .into_iter()
                    .filter(|r| r.2 != "reuse")
                    .map(|r| r.0)
                    .collect::<Vec<_>>(),
                [u]
            );
            cache.insert(u.into(), "stale".into());
        }
        cache.insert(u.into(), k);
    }
}
