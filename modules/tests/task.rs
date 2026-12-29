#![forbid(unsafe_code)]
use std::cell::Cell;
use tt_modules::{services::Call, task::*};
use State::*;

#[test]
fn packed_exhaustive_and_no_truncation() {
    for id in 0..16 {
        for level in 0..4 {
            for state in [Vacant, Ready, Running, Blocked] {
                let mut p = Packed::new(id, level, state).unwrap();
                assert_eq!((p.id(), p.priority(), p.state()), (id, level, state));
                assert!(!p.set_level(4));
                assert_eq!((p.id(), p.priority(), p.state()), (id, level, state));
                assert!(p.set_level(3 - level));
                p.set_state(Ready);
                assert_eq!((p.id(), p.priority(), p.state()), (id, 3 - level, Ready));
            }
        }
    }
    assert!(Packed::new(16, 0, Ready).is_none());
    assert!(Packed::new(usize::MAX, 0, Ready).is_none());
    assert!(Packed::new(0, 4, Ready).is_none());
}

struct Lease<'a>(&'a Cell<usize>);
impl Drop for Lease<'_> {
    fn drop(&mut self) {
        self.0.set(self.0.get() + 1);
    }
}

#[test]
fn rollback_and_finalization_order() {
    let releases = Cell::new(0);
    let trace = Cell::new(0u32);
    let log = |event| trace.set(trace.get() * 10 + event);
    let build = |slot| {
        Task::new(
            Recyclable {
                slot,
                allocation: Lease(&releases),
            },
            Packed::new(slot, 0, Vacant).unwrap(),
            (),
        )
    };
    let mut c = Controller::<_, 1>::default();
    let bad = c.create(
        |slot| {
            Chain(SetLevel(4), |t| {
                log(9);
                Ok(t)
            })
            .init(build(slot))
        },
        |_, _| panic!(),
    );
    assert_eq!(bad, Err(CreateError::Init(4)));
    assert_eq!(trace.get(), 0);
    assert_eq!(releases.get(), 1);
    assert!(c.get(0).is_none());
    assert_eq!(
        c.create(|i| Ok::<_, u8>(build(i)), |_, _| panic!()),
        Err(CreateError::NotReady)
    );
    let valid = |i| Chain(SetLevel(3), SetState(Ready)).init(build(i));
    assert_eq!(c.create(valid, |_, _| false), Err(CreateError::Rejected));
    assert_eq!(releases.get(), 3);
    assert!(c.get(0).is_none());
    let id = c
        .create(valid, |_, t| {
            log(1);
            t.priority() == 3
        })
        .unwrap();
    assert_eq!(
        c.create::<u8>(|_| panic!(), |_, _| panic!()),
        Err(CreateError::Full)
    );
    assert_eq!(c.set_priority(id, 4), Err(Error::InvalidLevel));
    assert_eq!(c.get(id).unwrap().priority(), 3);
    assert_eq!(c.retire(id, |_, _| false, |_| panic!()), Err(Error::Busy));
    assert_eq!(releases.get(), 3);
    c.retire(
        id,
        |_, _| {
            log(2);
            true
        },
        |t: Task<Recyclable<Lease<'_>>, Packed>| {
            t.retire(
                |_| log(3),
                |_| log(4),
                |s: Recyclable<Lease<'_>>| {
                    log(5);
                    assert_eq!(s.slot, id);
                    drop(s)
                },
            )
        },
    )
    .unwrap();
    assert_eq!((trace.get(), releases.get()), (12345, 4));
    assert_eq!(
        c.retire(id, |_, _| panic!(), |_| panic!()),
        Err(Error::Missing)
    );
    assert_eq!(releases.get(), 4);
}

#[test]
fn single_running_slot_and_illegal_transitions() {
    let mut c = Controller::<_, 2>::default();
    for id in 0..2 {
        assert_eq!(
            c.create(
                |slot| Ok::<_, ()>(Task::new(
                    Recyclable {
                        slot,
                        allocation: ()
                    },
                    Packed::new(slot, 0, Ready).unwrap(),
                    ()
                )),
                |_, _| true
            ),
            Ok(id)
        );
    }
    c.transition(0, Running).unwrap();
    assert_eq!(c.transition(1, Running), Err(Error::Busy));
    assert_eq!(c.transition(1, Blocked), Err(Error::InvalidState));
    assert_eq!(c.transition(0, Vacant), Err(Error::InvalidState));
    assert_eq!(c.transition(usize::MAX, Ready), Err(Error::Missing));
    assert_eq!(c.retire(0, |_, _| panic!(), |_| panic!()), Err(Error::Busy));
    c.transition(0, Blocked).unwrap();
    assert_eq!(c.transition(0, Running), Err(Error::InvalidState));
    c.transition(1, Running).unwrap();
    c.transition(0, Ready).unwrap();
    assert_eq!(c.get(1).unwrap().state(), Running);
    assert_eq!(c.get(0).unwrap().state(), Ready);
}

#[test]
fn permanent_minimal_priority_and_call() {
    let minimal = Task::new(Shared { handler: 9 }, (), ());
    assert_eq!(minimal.stack().handler, 9);
    let ranked = Task::new(Dedicated { slot: 0 }, Level(3), ());
    assert_eq!(ranked.priority(), 3);
    struct Port(u32);
    impl Call<32> for Port {
        fn call(&mut self, arg: u32) -> u32 {
            self.0 += 1;
            arg
        }
    }
    let mut port = Port(0);
    let mut caller = Task::new(Dedicated { slot: 1 }, Level(2), Reply::default());
    caller.call(&mut port, u32::MAX).unwrap();
    assert_eq!(caller.call(&mut port, 0), Err(Error::Busy));
    assert_eq!(port.0, 1);
    assert_eq!(caller.take_reply(), Some(u32::MAX));
    assert_eq!(caller.take_reply(), None);
    caller.call(&mut port, 7).unwrap();
    assert_eq!(caller.take_reply(), Some(7));
}
