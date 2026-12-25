use crate::graph::{leaves, Graph};
use std::collections::BTreeMap;
pub const PAIRS: [&str; 4] = [
    "lazy-free_list",
    "linked-free_list",
    "lazy-buddy",
    "lazy-free_list-kill",
];
pub fn pair(f: &[&str]) -> String {
    format!(
        "{}-{}{}",
        if f.contains(&"linked") {
            "linked"
        } else {
            "lazy"
        },
        if f.contains(&"buddy") {
            "buddy"
        } else {
            "free_list"
        },
        if f.contains(&"kill") { "-kill" } else { "" }
    )
}
pub fn decide(arch: &str, role: &str, f: &[&str], observed: bool) -> String {
    assert!(matches!(arch, "arm" | "ia32"));
    let on = |x: &str| f.contains(&x);
    let count = |ls: &[&str]| ls.iter().filter(|x| on(x)).count();
    let modes = ["full", "auto", "manual"];
    let manual = ["none", "ready", "book", "both"];
    let withdraw = ["withdraw-ready", "withdraw-book"];
    let providers: &[&str] = match role {
        "lifecycle" => &["linked", "buddy", "kill"],
        "sampler" => &[
            "external",
            "shift",
            "private",
            "one-buffer",
            "one-shot",
            "draining",
            "single-peer",
            "drain-peer",
        ],
        "edge" => &["external", "shift", "one-client", "cooperative"],
        _ => panic!("unknown role"),
    };
    assert_eq!(
        f.len(),
        count(&modes) + count(&manual) + count(&withdraw) + count(providers),
        "unknown or duplicate provider"
    );
    assert!(
        count(&modes) <= 1 && count(&manual) == usize::from(on("manual")),
        "conflicting mode or manual set"
    );
    let mut out = String::new();
    let mut add =
        |id: &str, owner: &str, stage: &str, action: &str, reason: &str, deps: &[&str]| {
            out.push_str(&format!(
                "{id},{owner},{stage},{action},{reason},{}\n",
                deps.join("+")
            ));
        };
    if role == "lifecycle" {
        let facts = BTreeMap::from([
            (
                "observed_pair",
                observed && PAIRS.contains(&pair(f).as_str()),
            ),
            ("fifo_peers", true),
            ("fixed_slots", true),
            ("ready_history", !on("withdraw-ready")),
            ("book_history", !on("withdraw-book")),
        ]);
        let rules = Graph::from([
            (
                "ordered",
                vec!["observed_pair", "fifo_peers", "ready_history"],
            ),
            (
                "disjoint",
                vec!["observed_pair", "fixed_slots", "book_history"],
            ),
        ]);
        for (id, owner, rule) in [
            ("ready", "Multi", "ordered"),
            ("book", "Controller", "disjoint"),
        ] {
            let need = leaves(rule, &rules, &facts.keys().copied().collect())
                .iter()
                .any(|k| !facts[k]);
            let retain = if on("manual") {
                on(id) || on("both")
            } else {
                !on("auto") || need
            };
            assert!(!need || retain, "manual omission lacks proof: {id}");
            let reason = if need {
                "missing paired evidence"
            } else if retain {
                "explicit guard"
            } else {
                "pinned built-in under matched N6 history"
            };
            add(
                id,
                owner,
                if retain { "runtime" } else { "assembly" },
                if retain { "keep" } else { "omit" },
                reason,
                &rules[rule],
            );
        }
        add(
            "frame",
            "port",
            "runtime",
            "keep",
            "check slot and saved SP before publication",
            &["fixed_slots", "lifecycle"],
        );
        add(
            "retire",
            "port",
            "trusted",
            "keep",
            "kernel stack and no restore after exit",
            &["lifecycle", arch],
        );
    } else {
        assert!(
            count(&withdraw) == 0 && (!on("manual") || on("none")),
            "inapplicable guard"
        );
        assert!(
            count(&["one-shot", "draining"]) <= 1
                && on("single-peer") == on("one-shot")
                && on("drain-peer") == on("draining"),
            "peer conflict"
        );
        let (proto, peer, assume) = if on("one-shot") {
            ("OneShot", "single", "one terminal response per issue")
        } else if on("draining") {
            ("Draining", "drain", "ordered barrier after producer stops")
        } else {
            ("Tagged", "tagged", "one clean session per boot")
        };
        assert!(
            proto == "Tagged" || on("private") || on("one-buffer"),
            "overlap needs tagged"
        );
        add(
            "wire",
            if role == "edge" { "Lane" } else { "Endpoint" },
            "runtime",
            "keep",
            if proto == "Tagged" {
                "match the current request"
            } else {
                "quarantine until terminal or barrier"
            },
            &[proto, if on("shift") { "Shift" } else { "Ring" }],
        );
        add("producer", "peer", "trusted", "keep", assume, &[peer]);
        add(
            "commit",
            "consumer",
            "runtime",
            "keep",
            "retain on refusal; compare original byte",
            &[
                if on("external") { "bitmap" } else { "core" },
                &format!("{role}_app"),
            ],
        );
        if role == "edge" {
            add(
                "loan",
                "Channel",
                "type+runtime",
                "keep",
                "stop before return; match domain independently of notice",
                &["edge", "core"],
            );
            add(
                "alarm",
                "Edge",
                "runtime",
                "keep",
                "confirm after restoration and goal match",
                &[arch, "edge"],
            );
        }
    }
    out
}
#[test]
fn conservative() {
    for f in [&["auto"][..], &["auto", "linked", "buddy"]] {
        assert!(!decide("arm", "lifecycle", f, false).contains(",omit,"));
    }
    assert_eq!(
        decide("arm", "lifecycle", &["auto", "withdraw-ready"], true)
            .matches(",omit,")
            .count(),
        1
    );
}
