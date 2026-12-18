use tinkertoy_rs::{
    attributes::{Identifier, Packed, Status},
    controller::{Controller, Failure, Properties},
    kernel::Priority as ReadPriority,
    memory::{Allocator, Book, Buddy, Exact, Fixed, FreeList},
    scheduler::{assembly::Fifo, Event::*, Multi, RoundRobin, State},
    task::Attributes,
};
#[test]
fn trim_without_changing_untimed_fifo() {
    type Engine<D, B> = Multi<4, 1, false, RoundRobin, Fifo<4>, D, B>;
    let mut full = Engine::<usize, u16>::with_storage(2, RoundRobin, Fifo::default());
    let mut bare = Engine::<(), ()>::with_storage((), RoundRobin, Fifo::default());
    for event in [
        Create(0, 0),
        Create(1, 0),
        Yield,
        Block,
        Wake(1),
        Yield,
        Terminate,
        Terminate,
    ] {
        assert_eq!(full.handle(event), bare.handle(event));
        for i in 0..2 {
            assert_eq!(full.state(i), bare.state(i));
            assert_eq!(bare.remaining(i), None);
        }
    }
    assert!(size_of::<Engine<(), ()>>() < size_of::<Engine<usize, u16>>());
    assert!(bare.handle(Create(0, 1)).is_err());
    bare.handle(Create(0, 0)).unwrap();
    bare.handle(Create(1, 0)).unwrap();
    for _ in 0..10 {
        assert_eq!(bare.handle(Tick), Ok(Some(0)))
    }
}
#[test]
fn live_properties_and_reuse() {
    type C = Controller<Fixed<64>, Exact, 2, 5, true, Multi<2, 5, true>, (Packed, Attributes)>;
    let mut c = C::assemble(Allocator::new(Fixed::new(2)), Multi::new(2));
    let observe = |c: &C, id, state, level, left| {
        let (p, a) = &c.get(id).unwrap().properties;
        assert_eq!((p.id(), p.state(), p.priority()), (id as u8, state, level));
        assert_eq!((a.id, a.priority, a.quantum), (id as u8, level, left));
    };
    for _ in 0..8 {
        assert_eq!(c.create(64, 4, |_| panic!()), Err(Failure::InvalidLevel));
        assert_eq!(c.create(64, 1, |b| Some(b.offset())), Ok(0));
        c.tick();
        observe(&c, 0, State::Running, 1, 1);
        assert_eq!(c.create(64, 3, |b| Some(b.offset())), Ok(1));
        observe(&c, 0, State::Ready, 1, 1);
        c.block().unwrap();
        c.set_priority(1, 2).unwrap();
        observe(&c, 1, State::Blocked, 2, 2);
        c.wake(1).unwrap();
        observe(&c, 1, State::Running, 2, 2);
        assert_eq!(c.set_priority(1, 4), Err(Failure::InvalidLevel));
        c.set_priority(1, 0).unwrap();
        observe(&c, 0, State::Running, 1, 1);
        c.kill(1).unwrap();
        c.terminate().unwrap();
        assert!(c.get(0).is_none() && c.get(1).is_none());
    }
}
#[test]
fn initialize_and_finalize_once() {
    use std::sync::atomic::{AtomicUsize, Ordering::SeqCst};
    static FREED: AtomicUsize = AtomicUsize::new(0);
    struct Owner(usize);
    impl Properties for Owner {
        fn build(_: u8, _: u8) -> Option<Self> {
            Some(Self(0))
        }
    }
    impl Drop for Owner {
        fn drop(&mut self) {
            FREED.fetch_add(self.0, SeqCst);
        }
    }
    type C = Controller<Fixed<64>, Exact, 1, 1, false, Multi<1, 1, false>, Owner>;
    let mut c = C::assemble(Allocator::new(Fixed::new(1)), Multi::new(1));
    assert_eq!(
        c.create_initialized(64, 0, |_, p| {
            p.0 = 1;
            None
        }),
        Err(Failure::InvalidEntry)
    );
    assert_eq!(FREED.load(SeqCst), 1);
    c.create_initialized(64, 0, |_, p| {
        p.0 = 2;
        Some(0)
    })
    .unwrap();
    c.block().unwrap();
    c.kill(0).unwrap();
    assert_eq!(FREED.load(SeqCst), 3);
    c.create_initialized(64, 0, |_, p| {
        p.0 = 4;
        Some(0)
    })
    .unwrap();
    c.terminate().unwrap();
    assert_eq!(FREED.load(SeqCst), 7);
}
#[test]
fn fragmented_order_and_full_arena() {
    let mut b = Buddy::<4>::new(16, 16);
    let a = b.take(64).unwrap();
    let x = b.take(16).unwrap();
    b.put(a).unwrap();
    let y = b.take(16).unwrap();
    assert_eq!(y.offset(), 80);
    b.put(x).unwrap();
    b.put(y).unwrap();
    let a = b.take(128).unwrap();
    let z = b.take(128).unwrap();
    assert!(b.take(64).is_none());
    b.put(a).unwrap();
    b.put(z).unwrap();
    assert_eq!(b.take(256).unwrap().offset(), 0);
    let mut heap = FreeList::<2>::new(128);
    let off = heap.take(64).unwrap().offset();
    assert_eq!(heap.release_offset(off + 1), None);
    assert_eq!(heap.release_offset(off), Some(64));
    assert_eq!(heap.release_offset(off), None);
}

#[cfg(feature = "alloc")]
#[test]
fn migration_rejects_foreign_tasks() {
    use tinkertoy_rs::scheduler::sparse::*;
    let mut s = Multi::<4, 4, false, _, _>::assemble(
        1,
        RoundRobin,
        Sparse::new(|_| -> Box<dyn Policy> { Box::new(Ordered::new(|_, _| false)) }),
    );
    for id in 0..4 {
        s.handle(Create(id, 1)).unwrap();
    }
    let mut foreign = Ordered::new(|_, _| false);
    foreign.push(12);
    let back = s.replace_policy(1, Box::new(foreign)).err().unwrap();
    assert_eq!(back.first(), Some(12));
    assert!(s
        .replace_policy(2, Box::new(Ordered::new(|_, _| false)))
        .is_err());
    assert!(s
        .replace_policy(1, Box::new(Ordered::new(|a, b| a > b)))
        .is_ok());
    assert_eq!(s.current(), Some(0));
    for id in [3, 2, 1] {
        assert_eq!(s.handle(Terminate), Ok(Some(id)))
    }
    assert_eq!(s.handle(Terminate), Ok(None));
}
