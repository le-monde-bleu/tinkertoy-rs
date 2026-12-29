#![forbid(unsafe_code)]
use tt_modules::{
    dispatcher::*,
    scheduler::{
        assembly::{Block, Create, Handle, Wake},
        Multi, State,
    },
    services::notification::*,
    syscall::{Call, Client},
};
type S = Multi<2, 1, true>;
type C = Pair<S>;
fn scheduler() -> S {
    let mut s = S::new(1);
    for i in 0..2 {
        s.send(Create(i, 0)).unwrap();
    }
    s
}
struct System;
impl Recipe<Routine<C>> for System {
    const TABLE: Table<Routine<C>> = Table::new(&[
        Binding::route(WAIT, C::receive),
        Binding::route(NOTIFY, C::wake),
    ]);
}
fn map(id: u8) -> Option<Routine<C>> {
    match id {
        WAIT => Some(C::receive),
        NOTIFY => Some(C::wake),
        _ => None,
    }
}
#[derive(Default)]
struct Audit(Vec<(Request, Option<Decision>)>);
impl Injector for Audit {
    fn before(&mut self, r: Request) {
        self.0.push((r, None))
    }
    fn after(&mut self, r: Request, d: Decision) {
        self.0.push((r, Some(d)))
    }
}
fn direct(c: &mut C, r: Request, h: &mut Audit) -> Decision {
    h.before(r);
    let d = match r.id {
        WAIT => c.receive(r),
        NOTIFY => c.wake(r),
        _ => r.deny(),
    };
    h.after(r, d);
    d
}
fn trace(mut dispatch: impl FnMut(&mut C, Request, &mut Audit) -> Decision) {
    let mut c = Pair::new(scheduler());
    let mut audit = Audit::default();
    let mut expected = Vec::new();
    for (caller, id, value, next, result) in [
        (0, 0, 0, 0, u32::MAX),
        (0, 255, 1, 0, u32::MAX),
        (0, NOTIFY, 4, 0, u32::MAX),
        (0, WAIT, 256, 0, u32::MAX),
        (0, WAIT, 4, 1, 0x7104),
        (1, WAIT, 4, 1, u32::MAX),
        (1, NOTIFY, 5, 1, u32::MAX),
        (1, NOTIFY, 4, 0, 0x8204),
        (0, WAIT, 255, 1, 0x71ff),
        (1, NOTIFY, 255, 0, 0x82ff),
    ] {
        let r = Request { caller, id, value };
        let d = Decision { next, result };
        assert_eq!(dispatch(&mut c, r, &mut audit), d);
        assert_eq!(c.scheduler().current(), Some(next));
        assert_eq!(
            c.scheduler().state(1 - next),
            Some(if next == 1 {
                State::Blocked
            } else {
                State::Ready
            })
        );
        expected.extend([(r, None), (r, Some(d))]);
    }
    assert_eq!(audit.0, expected);
}
#[test]
fn dispatcher_mapper_and_hooks() {
    trace(direct);
    trace(|c, r, h| dispatch_with(&System::TABLE, c, r, h));
    trace(|c, r, h| dispatch_with(&map, c, r, h));
    let mut c = Pair::new(scheduler());
    let r = Request {
        caller: 0,
        id: WAIT,
        value: 2,
    };
    assert_eq!(dispatch_with(&map, &mut c, r, &mut ()), r.resume(1, 0x7102));
}

// Same caller, independent transport and single-call adapter.
struct Port(Vec<(u8, u32)>);
impl Call<WAIT> for Port {
    fn call(&mut self, v: u32) -> u32 {
        self.0.push((WAIT, v));
        0x7100 + v
    }
}
impl Call<NOTIFY> for Port {
    fn call(&mut self, v: u32) -> u32 {
        self.0.push((NOTIFY, v));
        0x8200 + v
    }
}
fn application<P: Call<WAIT> + Call<NOTIFY>>(
    p: &mut P,
    receive: impl FnOnce(&mut P, u8) -> Result<(), u32>,
) {
    receive(p, 7).unwrap();
    notify(p, 7).unwrap();
}
#[test]
fn clients() {
    let mut port = Port(Vec::new());
    application(&mut port, wait);
    let mut calls = Vec::new();
    let mut p = Client::<System, _, Routine<C>>::new(|id, v| {
        calls.push((id, v));
        if id == WAIT {
            0x7100 | v
        } else {
            0x8200 | v
        }
    });
    application(&mut p, wait);
    // Only the WAIT codec changes. Keep the same transport and NOTIFY.
    application(&mut p, |port, tag| {
        let v = Call::<WAIT>::call(port, u32::from(tag));
        if v.to_le_bytes() == [tag, 0x71, 0, 0] {
            Ok(())
        } else {
            Err(v)
        }
    });
    assert_eq!(port.0, [(17, 7), (16, 7)]);
    assert_eq!(calls, port.0.repeat(2));
    let mut reject = Client::<System, _, Routine<C>>::new(|_, _| u32::MAX);
    assert_eq!(wait(&mut reject, 7), Err(u32::MAX));
}

// Independent service group. It uses the same scheduler and wire protocol,
// but stores the expected acknowledgement in a wider word.
struct Other {
    tasks: S,
    tag: Option<u32>,
    received: usize,
    completed: usize,
}
fn receive(c: &mut Other, r: Request) -> Decision {
    if r.caller != 0 || r.value > 255 || c.tag.is_some() {
        return r.deny();
    }
    let next = c.tasks.send(Block).unwrap().unwrap();
    c.received += 1;
    c.tag = Some(r.value);
    r.resume(next, 0x7100 + r.value)
}
fn wake(c: &mut Other, r: Request) -> Decision {
    if r.caller != 1 || c.tag != Some(r.value) {
        return r.deny();
    }
    let next = c.tasks.send(Wake(0)).unwrap().unwrap();
    c.completed += 1;
    c.tag = None;
    r.resume(next, 0x8200 + r.value)
}
fn checked(c: &mut Other, r: Request) -> Decision {
    let Ok(tag) = u8::try_from(r.value) else {
        return r.deny();
    };
    if r.caller != 0 || c.tasks.state(1) != Some(State::Ready) {
        return r.deny();
    }
    let Ok(Some(next)) = c.tasks.send(Block) else {
        return r.deny();
    };
    c.received += 1;
    c.tag = Some(tag.into());
    r.resume(next, 0x7100 | u32::from(tag))
}
#[test]
fn service_group_and_receive_only() {
    for rx in [receive as Routine<Other>, checked] {
        let mut c = Other {
            tasks: scheduler(),
            tag: None,
            received: 0,
            completed: 0,
        };
        let lookup = |id| match id {
            WAIT => Some(rx),
            NOTIFY => Some(wake as Routine<Other>),
            _ => None,
        };
        let mut reference = Pair::new(scheduler());
        for (id, value) in [
            (WAIT, 256),
            (NOTIFY, 8),
            (WAIT, 8),
            (WAIT, 8),
            (NOTIFY, 9),
            (NOTIFY, 8),
            (WAIT, 0),
            (NOTIFY, 0),
        ] {
            let r = Request {
                caller: c.tasks.current().unwrap(),
                id,
                value,
            };
            assert_eq!(
                dispatch_with(&lookup, &mut c, r, &mut ()),
                dispatch_with(&map, &mut reference, r, &mut ())
            );
            for k in 0..2 {
                assert_eq!(c.tasks.state(k), reference.scheduler().state(k));
            }
        }
        assert_eq!((c.received, c.completed, c.tag), (2, 2, None));
    }
}

#[test]
fn typed_key_cannot_reinterpret_reserved_numbers() {
    struct Key;
    impl TryFrom<u8> for Key {
        type Error = ();
        fn try_from(n: u8) -> Result<Self, ()> {
            assert!(n >= 16);
            (n == 200).then_some(Key).ok_or(())
        }
    }
    fn serve(count: &mut u8, r: Request) -> Decision {
        *count += 1;
        r.resume(r.caller, r.value)
    }
    let mut count = 0;
    for id in 0..=255 {
        let r = Request {
            caller: 3,
            id,
            value: 42,
        };
        let d = dispatch_with(&|_: Key| Some(serve as Routine<u8>), &mut count, r, &mut ());
        assert_eq!(d, if id == 200 { r.resume(3, 42) } else { r.deny() });
    }
    assert_eq!(count, 1);
}

#[test]
fn plain_table_preserves_caller_payload_and_denials() {
    const TABLE: Table<Routine<u32>> = Table::new(&[Binding::route(17, |hits, r| {
        *hits += 1;
        r.resume(r.caller + 1, r.value)
    })]);
    let mut hits = 0;
    for id in 0..=255 {
        for value in [0, u32::MAX] {
            let r = Request {
                caller: 3,
                id,
                value,
            };
            assert_eq!(
                TABLE.dispatch_to(&mut hits, 3, id, value),
                if id == 17 {
                    r.resume(4, value)
                } else {
                    r.deny()
                }
            );
        }
    }
    assert_eq!(hits, 2);
}
