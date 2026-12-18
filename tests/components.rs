use tinkertoy_rs::{
    memory::*,
    runtime::*,
    scheduler::{Error, Event::*, Multi, State},
    task::*,
    wire::*,
};
#[test]
fn lifecycle() {
    use std::cell::RefCell;
    let order = RefCell::new(vec![]);
    let mut a = Allocator::<_, Constant<8>>::new(FreeList::<2>::new(64));
    let b = a.allocate(57).unwrap();
    let t = Task {
        stack: Recyclable {
            sp: 0,
            allocation: b,
        },
        properties: (),
        io: (),
    };
    let steps = Chain(
        |mut s: Recyclable<tinkertoy_rs::memory::Block>| {
            s.save(s.allocation.size());
            Ok::<_, ()>(s)
        },
        |s: Recyclable<tinkertoy_rs::memory::Block>| {
            assert_eq!(s.sp(), 64);
            Ok(s)
        },
    );
    let t = Task {
        stack: steps.init(t.stack).unwrap(),
        ..t
    };
    t.retire(
        |_| order.borrow_mut().push(1),
        |_| order.borrow_mut().push(2),
        |stack: Recyclable<tinkertoy_rs::memory::Block>| {
            a.free(stack.allocation).unwrap();
            order.borrow_mut().push(3)
        },
    );
    assert_eq!(*order.borrow(), vec![1, 2, 3]);
    assert!(a.allocate(64).is_some());
    let fail = Chain(
        |_: usize| Err::<usize, _>(1),
        |_: usize| -> Result<usize, i32> { panic!() },
    );
    assert_eq!(fail.init(0), Err(1));
}
#[test]
fn register_contract() {
    assert_eq!(core::mem::size_of::<Frame>(), 64);
    let mut f = Frame::entry(0x101, 0x200);
    assert_eq!((f.pc, f.lr, f.xpsr), (0x100, 0x201, 1 << 24));
    struct Service;
    impl<C: Call> Mapper<C> for Service {
        type Next = u8;
        fn route(&mut self, r: Request, f: &mut C) -> u8 {
            assert_eq!(r, Request::Service(3));
            f.reply(f.argument(1).unwrap() + 1);
            7
        }
    }
    f.args[1] = 15;
    let result = dispatch(&mut Service, &mut f, identify(11, 3), |_, f| {
        assert_eq!(f.argument(0), Some(16))
    });
    assert_eq!(result, 7);
    assert_eq!(identify(22, 3), Request::Receive);
    assert_eq!(identify(15, 3), Request::Tick);
    assert_eq!(identify(9, 3), Request::Unknown);
}
#[test]
fn shared_stack() {
    let mut m = Sensor::new();
    assert_eq!(m.post(Id(0), 1), Err(Id(0)));
    assert_eq!(m.post(Id(1), 1024), Ok(Some(Id(1))));
    assert_eq!(m.post(Id(3), 896), Ok(Some(Id(3))));
    assert_eq!(m.post(Id(2), 768), Ok(None));
    assert_eq!(m.complete(), Some((896, Some(Id(2)))));
    assert_eq!(m.complete(), Some((896, None)));
    assert_eq!(m.complete(), Some((1024, None)));
    assert_eq!(m.complete(), None);
    let mut a = Valve::new();
    assert_eq!(a.post(Id(1), 1024), Ok(Some(Id(1))));
    assert_eq!(a.post(Id(3), 896), Ok(None));
    assert_eq!(a.post(Id(2), 896), Ok(None));
    assert_eq!(a.complete(), Some((1024, Some(Id(3)))));
    assert_eq!(a.complete(), Some((1024, Some(Id(2)))));
    assert_eq!(a.complete(), Some((1024, None)));
}
#[test]
fn blocked_receive() {
    let mut w = Workers::new(core::array::from_fn(|_| Task {
        stack: Dedicated::default(),
        properties: (),
        io: Receive::default(),
    }));
    for i in 1..4 {
        assert_eq!(w.current(), i);
        assert_eq!(w.block((i - 1) * 32, 32), Some(i))
    }
    assert_eq!(w.current(), 0);
    let mut data = [0; 96];
    for i in 0..96 {
        let id = w.byte(i, |addr, b| data[addr] = b);
        if i % 32 == 31 {
            assert_eq!(id, Some(i as usize / 32 + 1))
        } else {
            assert_eq!(id, None)
        }
    }
    assert_eq!(data, core::array::from_fn(|i| i as u8));
    assert!(!w.pending());
    for i in 1..4 {
        assert_eq!(w.current(), i);
        w.block(0, 32);
    }
}
#[test]
fn watering() {
    assert_eq!(Watch::ForDry.sample(29), Some(DRY));
    assert_eq!(Watch::ForDry.sample(30), None);
    assert_eq!(Watch::ForWet.sample(50), None);
    assert_eq!(Watch::ForWet.sample(51), Some(WET));
    let mut g = Gate::default();
    assert!(!g.set(false));
    assert!(g.set(true));
    assert!(!g.set(true));
    assert!(g.set(false));
    assert_eq!(decode(message(EMPTY, 900)), Some((EMPTY, 900)));
    assert_eq!(decode([0; 8]), None);
}
#[test]
fn protocol() {
    let mut frame = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x01\0\0\0";
    let mut out = [0; 64];
    let n = translate(&frame, &mut out).unwrap();
    assert_eq!(
        &out[..n],
        b"POST /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n\x01\0\0\0"
    );
    assert_eq!(translate(&frame, &mut out[..n - 1]), None);
    frame[27] = 0;
    assert_eq!(translate(&frame, &mut out), None);
    for i in 0..32 {
        for byte in 0..=255 {
            let mut alt = frame;
            alt[i] = byte;
            let _ = translate(&alt, &mut out);
        }
    }
}
#[test]
fn multi_queue() {
    let mut s = Multi::<4, 3, true>::new(2);
    for (event, next) in [
        (Create(0, 0), Some(0)),
        (Create(1, 1), Some(1)),
        (Create(2, 1), Some(1)),
        (Tick, Some(1)),
        (Tick, Some(2)),
        (Block, Some(1)),
        (Priority(2, 2), Some(1)),
        (Wake(2), Some(2)),
        (SelfPriority(0), Some(1)),
        (Kill(0), Some(1)),
        (Terminate, Some(2)),
        (Yield, Some(2)),
        (QuantumExpired, Some(2)),
        (Terminate, None),
    ] {
        assert_eq!(s.handle(event), Ok(next), "{event:?}")
    }
    assert_eq!(s.handle(Terminate), Err(Error::Idle));
    assert_eq!(s.handle(Wake(2)), Err(Error::WrongState));
    assert_eq!(s.state(1), Some(State::Vacant));
}
#[test]
fn pools() {
    fn run<B: Book>(mut b: B) {
        let x = b.take(7).unwrap();
        let y = b.take(16).unwrap();
        assert_eq!(b.take(1), None);
        assert_ne!(x.offset(), y.offset());
        b.put(x).unwrap();
        let z = b.take(8).unwrap();
        assert_eq!(z.offset(), 0);
        b.put(y).unwrap();
        b.put(z).unwrap();
    }
    run(Bounded::<16, false>::new(2));
    run(Bounded::<16, true>::new(2));
    assert_eq!(PowerOfTwo::size(33), Some(64));
    assert_eq!(Constant::<8>::size(usize::MAX), None);
    assert_eq!(Exact::size(0), None);
}
#[test]
fn variable_allocators() {
    fn exercise<B: Book>(mut book: B) {
        let mut live = vec![];
        let mut seed = 47u32;
        for _ in 0..4000 {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            if !live.is_empty() && seed % 3 == 0 {
                book.put(live.swap_remove(seed as usize % live.len()))
                    .unwrap()
            } else if let Some(b) = book.take(1 + seed as usize % 63) {
                assert!(b.offset() + b.size() <= 256);
                for x in &live {
                    assert!(
                        x.offset() + x.size() <= b.offset() || b.offset() + b.size() <= x.offset()
                    )
                }
                live.push(b)
            }
        }
        for b in live {
            book.put(b).unwrap()
        }
        assert_eq!(book.take(256).unwrap().offset(), 0);
    }
    exercise(FreeList::<32>::new(256));
    exercise(Buddy::<8>::new(8, 32));
}

#[test]
fn checked_receive_does_not_advance_on_wrong_destination() {
    use core::mem::MaybeUninit;
    let mut w = Workers::new(core::array::from_fn(|_| Task {
        stack: Dedicated::default(),
        properties: (),
        io: Receive::default(),
    }));
    let mut a = [MaybeUninit::uninit(); 2];
    let mut b = [MaybeUninit::uninit(); 2];
    assert_eq!(
        w.drain_into(&mut a, || panic!("unexpected read")),
        Err(ReceiveError::Idle)
    );
    assert_eq!(w.block(a.as_mut_ptr() as usize, 2), Some(1));
    assert_eq!(w.block(b.as_mut_ptr() as usize, 2), Some(2));
    assert_eq!(
        w.drain_into(&mut b, || panic!("unexpected read")),
        Err(ReceiveError::WrongBuffer)
    );
    assert_eq!(
        w.drain_into(&mut a[..1], || panic!("unexpected read")),
        Err(ReceiveError::WrongBuffer)
    );
    assert_eq!(w.threads[1].io.done, 0);
    assert_eq!(
        w.drain_into(&mut a, {
            let mut bytes = [11].into_iter();
            move || bytes.next()
        }),
        Ok(None)
    );
    assert_eq!(
        w.drain_into(&mut a, {
            let mut bytes = [12].into_iter();
            move || bytes.next()
        }),
        Ok(Some(1))
    );
    assert_eq!(
        w.drain_into(&mut a, || panic!("unexpected read")),
        Err(ReceiveError::WrongBuffer)
    );
    assert_eq!(
        w.drain_into(&mut b, {
            let mut bytes = [21].into_iter();
            move || bytes.next()
        }),
        Ok(None)
    );
    assert_eq!(
        w.drain_into(&mut b, {
            let mut bytes = [22].into_iter();
            move || bytes.next()
        }),
        Ok(Some(2))
    );
    assert_eq!(w.destination(), None);
}
