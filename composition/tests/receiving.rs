#![cfg(feature = "machine")]
#![forbid(unsafe_code)]
use tt_composition::machine::{dispatch_rx, finish_event};
use tt_modules::{
    dispatcher::{Binding, Request, Routine, Table},
    execution::{Events, Registry},
    scheduler::{assembly::Fifo, Multi, RoundRobin},
    services::{
        pool::{Pool, Writer},
        requests::Requests,
    },
};
use tt_startup::{Action, Context, Trap};

#[test]
fn no_receive_side_effect_for_word_unknown_denied_or_tick() {
    const MAP: Table<Routine<()>> = Table::new(&[
        Binding::route(20, |_, r| r.resume(r.caller, r.value)),
        Binding::route(21, |_, r| r.resume(r.caller, 0)),
    ]);
    for (t, v, result) in [
        (Trap::Service(20), 0, 0),
        (Trap::Service(21), 0, 9),
        (Trap::Service(20), u32::MAX, u32::MAX),
        (Trap::Service(90), 0, u32::MAX),
        (Trap::Tick, 0, u32::MAX),
        (Trap::Receive, 0, 9),
    ] {
        let mut reads = 0;
        let c = Context {
            current: 3,
            window_start: 0,
            offset: 0,
            read: &mut || {
                reads += 1;
                Some(9)
            },
        };
        let action = dispatch_rx(
            &mut (),
            &MAP,
            c,
            t,
            v,
            |id| id == 21,
            |_, read| read().unwrap() as usize,
        );
        if result == 9 {
            assert!(matches!(action, Action::Run(9, 0)));
            assert_eq!(reads, 1)
        } else {
            assert!(matches!(action,Action::Run(3,x) if x==result));
            assert_eq!(reads, 0)
        }
    }
}
#[test]
fn two_readers_three_bytes_and_stale_ticket() {
    let pool = Pool::<(), 2, 3>::new();
    let mut rx = pool.attach(0).unwrap();
    let run =
        Multi::<3, 1, false, _, Fifo<3>, (), ()>::with_storage((), RoundRobin, Fifo::default());
    let mut q =
        Requests::<Option<Writer<'_, (), 3>>, _, _, 3, 2, 3>::new(run, Fifo::<3>::default());
    let req = |caller, value| Request {
        caller,
        id: 21,
        value,
    };
    assert_eq!(q.start_service(req(1, 0)), req(1, 0).deny());
    q.start();
    let t = rx.request().unwrap();
    let seq = t.sequence();
    for bad in [req(0, seq), req(2, seq), req(1, seq + 1)] {
        assert_eq!(q.grant_service(bad, &pool), bad.deny());
        assert_eq!(q.current(), 1);
    }
    assert_eq!(q.grant_service(req(1, seq), &pool).next, 2);
    let mut input = [4, 5].into_iter();
    q.drain(|| input.next());
    assert!(rx.take(t).is_none());
    q.drain(|| Some(6));
    assert_eq!(rx.take(t), Some([4, 5, 6]));
    assert!(rx.take(t).is_none());
}
extern "C" fn entry() -> ! {
    panic!()
}
#[test]
fn periodic_skips_busy_and_completion_prefers_pending() {
    let mut e = Events::<_, 1, 1, false>::new(Registry([None, Some(entry), Some(entry)]));
    let mut t = 0;
    assert!(e.periodic::<2>(&mut t, 1).unwrap().is_none());
    assert!(e.periodic::<2>(&mut t, 1).unwrap().is_some());
    for _ in 0..2 {
        assert!(e.periodic::<2>(&mut t, 1).unwrap().is_none());
    }
    assert_eq!(t, 0);
    assert!(e.post(2).unwrap().is_none());
    assert!(matches!(
        finish_event(e.complete(), || panic!()),
        Action::Return(Some(_))
    ));
    assert_eq!(e.current(), 2);
    assert!(matches!(
        finish_event(e.complete(), || Some(entry)),
        Action::Return(Some(_))
    ));
    assert!(matches!(
        finish_event(e.complete(), || panic!()),
        Action::Run(0, u32::MAX)
    ));
}
