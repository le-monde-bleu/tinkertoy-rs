#![forbid(unsafe_code)]
use tt_modules::services::full::*;

#[test]
fn bindings() {
    fn same<P, M: Select<P, Flag = F>, F>() {}
    same::<Direct, Auto, InSlot>();
    same::<Direct, Manual<InSlot>, InSlot>();
    same::<Direct, All, Separate>();
    same::<Split, Auto, Separate>();
    same::<Split, Manual<Separate>, Separate>();
    assert!(size_of::<Bound<Direct, Auto, 2, 2>>() < size_of::<Bound<Direct, All, 2, 2>>());
}

#[test]
fn delayed_return() {
    fn check<M: Select<Split, Flag = Separate>>() {
        let c = Bound::<Split, M, 1, 1>::new();
        let mut owner = c.owner().unwrap();
        for cancel in [true, false] {
            let r = owner.issue(0, 7).unwrap();
            let mut w = c.lend(0, r.sequence()).unwrap();
            assert!(w.push(42));
            let receipt = w.finish().ok().unwrap().defer();
            if cancel {
                assert!(owner.cancel(r, 7));
            } else {
                assert!(owner.complete(r, r.sequence()));
            }
            assert!(!owner.complete(r, r.sequence()));
            assert!(!owner.confirm_stopped(r) && !owner.notify(r));
            assert!(owner.issue(0, 7).is_err() && c.lend(0, r.sequence()).is_none());
            receipt.confirm();
            assert!(owner.confirm_stopped(r) && !owner.confirm_stopped(r));
            assert_eq!(owner.notify(r), !cancel);
        }
    }
    check::<All>();
    check::<Auto>();
    check::<Manual<Separate>>();
}
