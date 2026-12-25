use std::collections::{BTreeMap as Map, BTreeSet as Set};
pub type Graph<'a> = Map<&'a str, Vec<&'a str>>;
pub fn leaves<'a>(key: &'a str, graph: &Graph<'a>, roots: &Set<&'a str>) -> Set<&'a str> {
    fn visit<'a>(
        k: &'a str,
        g: &Graph<'a>,
        r: &Set<&'a str>,
        path: &mut Set<&'a str>,
        out: &mut Set<&'a str>,
    ) {
        if r.contains(k) {
            assert!(!g.contains_key(k), "conflicting provider");
            out.insert(k);
            return;
        }
        assert!(path.insert(k), "cycle at {k}");
        let deps = g.get(k).expect("missing prerequisite");
        assert!(!deps.is_empty(), "empty proof");
        for d in deps {
            visit(d, g, r, path, out)
        }
        path.remove(k);
    }
    let mut out = Set::new();
    visit(key, graph, roots, &mut Set::new(), &mut out);
    out
}
#[test]
#[should_panic(expected = "cycle")]
fn cyclic() {
    leaves(
        "a",
        &Graph::from([("a", vec!["b"]), ("b", vec!["a"])]),
        &Set::new(),
    );
}
#[test]
#[should_panic(expected = "missing")]
fn missing() {
    leaves("a", &Graph::new(), &Set::new());
}
#[test]
#[should_panic(expected = "conflicting")]
fn ambiguous() {
    leaves("a", &Graph::from([("a", vec!["b"])]), &Set::from(["a"]));
}
#[test]
#[should_panic(expected = "empty")]
fn empty() {
    leaves("a", &Graph::from([("a", vec![])]), &Set::new());
}
