use tinkertoy_rs::{
    controller::{Controller, Failure},
    heap::Heap,
    kernel::{Cooperative, Fifo, Kernel},
    memory::{Allocator, Book, Buddy, Constant, Exact, FreeList},
    runtime::Id,
    scheduler::{assembly::Fifo as Queue, Event, Multi, RoundRobin},
    wire::translate,
};

#[test]
fn static_slot_ids_reject_truncation_and_reserved_zero() {
    for n in [0, 4, 257, u32::MAX] {
        assert_eq!(Id::service(n), None);
    }
    for n in 1..=3 {
        assert_eq!(Id::service(n), Some(Id(n as u8)));
    }
}

#[test]
fn fresh_and_imported_schedulers_have_distinct_contracts() {
    type Engine = Multi<2, 2, true, RoundRobin, Queue<2>>;
    type Tasks = Controller<FreeList<2>, Exact, 2, 2, true, Engine>;
    let store = || Allocator::new(FreeList::new(128));
    let mut c = Tasks::from_fresh(store(), Engine::fresh(1, RoundRobin, Queue::default()));
    assert_eq!(c.create(64, 2, |_| panic!()), Err(Failure::InvalidLevel));
    assert_eq!(c.create_at::<1>(64, |_| None), Err(Failure::InvalidEntry));
    assert_eq!(c.create_at::<1>(64, |b| Some(b.offset())), Ok(0));
    assert_eq!(c.create(64, 0, |b| Some(b.offset())), Ok(1));
    assert_eq!(c.create_at::<1>(64, |_| panic!()), Err(Failure::Full));
    // No running task, but a blocked slot: the general import must still reject it.
    let mut s = Engine::assemble(1, RoundRobin, Queue::default());
    s.handle(Event::Create(0, 0)).unwrap();
    s.handle(Event::Block).unwrap();
    assert!(s.current().is_none());
    assert!(std::panic::catch_unwind(|| Tasks::assemble(store(), s)).is_err());
}

#[test]
fn fixed_request_still_checks_capacity_and_owner() {
    const POOL: Buddy<8> = Buddy::new(8, 32);
    let mut pool = POOL;
    assert_eq!(pool.take(256).unwrap().size(), 256);
    let mut a = [0; 80];
    let mut b = [0; 80];
    let mut x = Heap::<Constant<8>>::new(&mut a).unwrap();
    let mut y = Heap::<Constant<8>>::new(&mut b).unwrap();
    let token = x.allocate_fixed::<64>().unwrap();
    assert!(x.allocate_fixed::<8>().is_none());
    let token = y.free(token).unwrap_err();
    x.free(token).unwrap();
    assert!(x.allocate_fixed::<64>().is_some());
}

#[test]
fn fifo_shift_only_moves_the_live_prefix() {
    fn exercise<const N: usize>() {
        let mut k = Kernel::<usize, Fifo, Cooperative, N>::new();
        for _ in 0..3 {
            for n in 0..=N {
                k.post(n).unwrap();
            }
            assert_eq!(k.post(100), Err(100));
            for n in 0..=N {
                assert_eq!(k.leave(), Some(n));
            }
            assert_eq!(k.leave(), None);
        }
    }
    exercise::<0>();
    exercise::<1>();
    exercise::<3>();
    exercise::<32>();
}

#[test]
fn graphic_ascii_headers_and_opaque_payload() {
    let mut frame = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x00\x80\xff\x01";
    let mut out = [0; 64];
    for i in [5, 18] {
        let saved = frame[i];
        for b in 0..=255u8 {
            frame[i] = b;
            let n = translate(&frame, &mut out);
            assert_eq!(n.is_some(), b.is_ascii_graphic());
            if let Some(n) = n {
                assert_eq!(&out[n - 4..n], &frame[28..]);
                assert!(translate(&frame, &mut out[..n - 1]).is_none());
            }
        }
        frame[i] = saved;
    }
}
