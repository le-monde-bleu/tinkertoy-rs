//! A semantic control for the old Book interface. Allocation offsets are observable here.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    grant::{Ledger, Placement},
    memory::{Book, Buddy, FreeList},
    placement::{BuddyFit, FirstFit},
};
fn compare<P: Placement>(name: &str, mut old: impl Book) {
    let mut ledger = Ledger::<8>::new(64);
    let mut live = Vec::new();
    for _ in 0..3 {
        let before = old.take(16).unwrap();
        let after = ledger.reserve::<P>(16, 8).unwrap();
        assert_eq!(
            (before.offset(), before.size()),
            (after.start, after.length)
        );
        live.push(before);
    }
    for _ in 0..2 {
        let b = live.remove(0);
        assert_eq!(ledger.remove(b.offset()), Some(b.size()));
        old.put(b).unwrap();
    }
    let x = old.take(8).unwrap();
    let y = ledger.reserve::<P>(8, 8).unwrap();
    assert_eq!(x.size(), y.length);
    println!("{},{},{},{}", name, x.offset(), y.start, y.length);
    old.put(x).unwrap();
    assert_eq!(ledger.remove(y.start), Some(8));
    for b in live {
        assert_eq!(ledger.remove(b.offset()), Some(b.size()));
        old.put(b).unwrap();
    }
    assert_eq!(old.take(64).unwrap().size(), 64);
    assert_eq!(ledger.reserve::<P>(64, 8).unwrap().length, 64);
}
fn main() {
    println!("policy,r38_start,r39_start,length");
    compare::<FirstFit>("free_list", FreeList::<8>::new(64));
    compare::<BuddyFit>("buddy", Buddy::<2>::new(8, 8));
}
