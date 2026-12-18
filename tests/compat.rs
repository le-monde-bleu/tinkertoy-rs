use tinkertoy_rs::{
    controller::Controller,
    heap::Heap,
    memory::*,
    overlay::FastList,
    scheduler::{Event::*, *},
    task::*,
};
#[test]
fn batch_atomic_and_quantum() {
    let mut s = Multi::<4, 2, true>::new(3);
    for event in [Create(0, 0), Tick, Create(1, 1), Block, Create(2, 1), Block] {
        s.handle(event).unwrap();
    }
    assert_eq!(s.remaining(0), Some(2));
    assert_eq!(s.wake_many(&[1, 2, 1]), Err(Error::WrongState));
    assert_eq!(s.state(1), Some(State::Blocked));
    assert_eq!(s.wake_many(&[1, 2]), Ok(Some(1)));
    assert_eq!(s.kill_many(&[2, 1]), Err(Error::WrongState));
    assert_eq!(s.state(2), Some(State::Ready));
    assert_eq!(s.handle(Kill(1)), Err(Error::WrongState));
    assert_eq!(s.kill_many(&[2]), Ok(Some(1)));
    assert_eq!(s.handle(Terminate), Ok(Some(0)));
    s.handle(Create(1, 0)).unwrap();
    assert_eq!(s.handle(Tick), Ok(Some(0)));
    assert_eq!(s.handle(Tick), Ok(Some(1)));
}
#[test]
fn wake_policy_and_delegates() {
    let trace = std::cell::RefCell::new(Vec::new());
    let rules = Observe(
        Observe(RoundRobin, |c| trace.borrow_mut().push((0, c))),
        |c| trace.borrow_mut().push((1, c)),
    );
    let mut s = Multi::<2, 1, false, _>::with_rules(1, rules);
    for event in [Create(1, 0), Block, Create(0, 0), Wake(1)] {
        s.handle(event).unwrap();
    }
    assert_eq!(s.current(), Some(0));
    assert_eq!(s.handle(Tick), Ok(Some(1)));
    assert_eq!(
        trace.borrow()[..4],
        [
            (0, Change::Ready(1)),
            (1, Change::Ready(1)),
            (0, Change::Next(1)),
            (1, Change::Next(1))
        ]
    );
}
#[cfg(feature = "alloc")]
#[test]
fn lazy_heterogeneous_queues() {
    use sparse::*;
    let mut made = vec![];
    let backend = Sparse::new(|level| -> Box<dyn Policy> {
        made.push(level);
        if level == 99999 {
            Box::new(Ordered::new(|a, b| a > b))
        } else {
            Box::new(Ordered::new(|_, _| false))
        }
    });
    let mut s = Multi::<4, 100000, true, _, _>::assemble(1, RoundRobin, backend);
    for event in [
        Create(0, 0),
        Create(1, 99999),
        Create(2, 99999),
        Create(3, 99999),
    ] {
        s.handle(event).unwrap();
    }
    for id in [3, 2, 0] {
        assert_eq!(s.handle(Terminate), Ok(Some(id)));
    }
    assert_eq!(made, [0, 99999, 0, 99999]);
}
#[test]
fn pools_and_tree() {
    assert_eq!(Constant::<3>::size(usize::MAX), Some(usize::MAX));
    assert_eq!(Constant::<0>::size(1), None);
    let mut p = Fast::<8, 3>::new(65);
    assert!(p.take(4).is_none());
    for i in 0..65 {
        assert_eq!(p.take(8).unwrap().offset(), 8 * i)
    }
    assert!(p.take(8).is_none());
    assert!(FastList::<8>::try_new(&mut [0; 17]).is_none());
    let mut a = [0; 80];
    let mut h = Heap::<Constant<8>>::new_aligned(&mut a[1..]).unwrap();
    let b = h.allocate(7).unwrap();
    assert_eq!(h.bytes(&b).unwrap().as_ptr() as usize % 8, 0);
    let mut tree = Buddy::<8>::new(8, 32);
    let a = tree.take(13).unwrap();
    assert_eq!(tree.allocation_at(15), Some((0, 16)));
    assert_eq!(tree.allocation_at(16), None);
    let mut used = vec![];
    tree.inspect(|i, len, state| {
        if state == Node::Used {
            used.push((i, len))
        }
    });
    assert_eq!(used, [(0, 16)]);
    tree.put(a).unwrap();
    let mut nodes = vec![];
    tree.inspect(|i, len, state| nodes.push((i, len, state)));
    assert_eq!(nodes, [(0, 256, Node::Free)]);
}
#[test]
fn extended_call_and_assignment() {
    let mut c = Controller::<_, Exact, 1, 2, true>::new(Allocator::new(FreeList::<1>::new(64)), 1);
    let mut frame = X86Frame::default();
    let mut call = X86Call {
        frame: &mut frame,
        args: &[64, 1, 1, 2, 3, 4],
    };
    assert!(c.create_args::<5>(&mut call, |_, _| panic!()).is_err());
    assert_eq!(call.frame.eax, u32::MAX);
    assert_eq!(
        c.create_args::<4>(&mut call, |_, args| Some(args.iter().sum::<u32>() as usize)),
        Ok(0)
    );
    assert_eq!(c.get(0).unwrap().stack.sp, 10);
    let mut data = [0; 32];
    let stack = Assigned::build(&mut data, |b| {
        b[24] = 123;
        Some(24)
    })
    .unwrap();
    assert_eq!(stack.sp(), 24);
    assert_eq!(data[24], 123);
}
#[test]
fn injector_order_and_event_depth() {
    struct M;
    impl Mapper<Frame> for M {
        type Next = usize;
        fn route(&mut self, _: Request, _: &mut Frame) -> usize {
            3
        }
    }
    let chain = Chain(
        |_: &mut M, p: usize, n: &mut usize| *n += p,
        |_: &mut M, _: usize, n: &mut usize| *n *= 2,
    );
    assert_eq!(
        dispatch_with(&mut M, &mut Frame::default(), Request::Tick, 4, chain),
        14
    );
    use tinkertoy_rs::{
        kernel::{Highest, Preempt},
        runtime::{Events, Id},
    };
    let mut e = Events::<Highest, Preempt, 10, 6, 8>::new();
    for i in 1..=6 {
        assert_eq!(e.post(Id(i), i as usize), Ok(Some(Id(i))))
    }
    assert_eq!(e.post(Id(7), 7), Err(Id(7)));
    for i in (1..=6).rev() {
        assert_eq!(e.complete(), Some((i, None)))
    }
}

#[test]
fn logical_bits() {
    for len in [0, 1, 31, 32, 33, 64, 65, 96] {
        let mut bits = BitVector::<3>::new(len, true);
        assert!(!bits.set(len, true));
        assert_eq!(bits.indices(0..=100).count(), len);
        for i in 0..len {
            assert_eq!(bits.first(), Some(i));
            assert!(bits.set(i, false))
        }
        assert_eq!(bits.first(), None);
    }
    let mut bits = BitVector::<3>::new(65, false);
    for i in [1, 31, 32, 64] {
        bits.set(i, true);
    }
    assert_eq!(bits.indices(2..=63).rev().collect::<Vec<_>>(), [32, 31]);
}
