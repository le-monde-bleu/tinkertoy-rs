use tinkertoy_rs::{
    controller::{Controller, Failure, Fields, Properties},
    memory::{Allocator, Book, Buddy, Exact, Fixed, FreeList},
    schedule_profile,
    scheduler::{assembly::*, Error, Multi, Ready, RoundRobin, State},
    task::Attributes,
};
schedule_profile!(Life {
    Create=>Higher,Wake=>Balance,Block=>Standard,Yield=>Standard,Terminate=>Standard,Kill=>Keep,
    Tick=>Countdown<Standard>,Priority=>Keep,SelfPriority=>Balance,QuantumExpired=>Standard
});
fn workload<B: Book, T: Properties, Q: tinkertoy_rs::scheduler::Fits<2, 4>>(book: B, queue: Q) {
    let scheduler = Multi::<2, 4, true, _, _>::assemble(2, RoundRobin, queue);
    let mut c = Controller::<_, Exact, 2, 4, true, _, T>::assemble(
        Allocator::new(book),
        Assembler::<_, Life>::new(scheduler),
    );
    for _ in 0..8 {
        assert_eq!(c.create(64, 1, |_| None), Err(Failure::InvalidEntry));
        assert_eq!(c.create(64, 1, |b| Some(b.offset())), Ok(0));
        assert_eq!(c.create(64, 3, |b| Some(b.offset())), Ok(1));
        assert_eq!(c.current(), Some(1));
        c.block().unwrap();
        assert_eq!(c.current(), Some(0));
        c.wake(1).unwrap();
        assert_eq!(c.current(), Some(1));
        c.kill(0).unwrap();
        c.kill(1).unwrap();
        assert_eq!(c.current(), None);
    }
}
struct Make;
impl PolicyMaker for Make {
    fn create(&mut self, _: usize) -> Order {
        |_, _, _| false
    }
}
fn configs<T: Properties>() {
    macro_rules! run {
        ($q:expr) => {
            workload::<_, T, _>(Fixed::<64>::new(2), $q);
            workload::<_, T, _>(FreeList::<2>::new(128), $q);
            workload::<_, T, _>(Buddy::<1>::new(64, 2), $q);
        };
    }
    run!(Fifo::<2>::default());
    run!(Lazy::<2, 4, _>::new(Make));
}
#[test]
fn controller_matrix() {
    configs::<()>();
    configs::<Fields<u32, u32>>();
    configs::<Attributes>();
    let f = Fields::<u32, u32>::build(13, 5).unwrap();
    assert_eq!((f.id, f.level), (13, 5));
}
#[test]
fn lifecycle_of_per_level_policy() {
    use std::cell::RefCell;
    struct Factory<'a>(&'a RefCell<Vec<(usize, bool)>>);
    impl PolicyMaker for Factory<'_> {
        fn create(&mut self, l: usize) -> Order {
            self.0.borrow_mut().push((l, true));
            if l == 1 {
                |_, a, b| a > b
            } else {
                |_, _, _| false
            }
        }
        fn destroy(&mut self, l: usize) {
            self.0.borrow_mut().push((l, false))
        }
    }
    let events = RefCell::new(vec![]);
    {
        let mut q = Lazy::<4, 2, _>::new(Factory(&events));
        for (l, i) in [(0, 0), (1, 1), (1, 2)] {
            q.push(l, i, |_, _, _| false)
        }
        assert_eq!(q.top(), Some((1, 2)));
        q.remove(1, 1);
        q.remove(1, 2);
        assert_eq!(q.top(), Some((0, 0)));
        q.push(1, 3, |_, _, _| false);
    }
    assert_eq!(
        events.into_inner(),
        [
            (0, true),
            (1, true),
            (1, false),
            (1, true),
            (0, false),
            (1, false)
        ]
    );
}
#[test]
fn typed_priority_and_expiry() {
    let mut s = Assembler::<_, Life>::new(Multi::<3, 3, true>::new(2));
    s.send(Create(0, 1)).unwrap();
    s.send(Create(1, 0)).unwrap();
    assert_eq!(s.send(Priority(1, 2)), Ok(Some(0)));
    assert_eq!(s.send(SelfPriority(2)), Ok(Some(1)));
    assert_eq!(s.send(QuantumExpired), Ok(Some(0)));
    assert_eq!(s.send(Tick), Ok(Some(0)));
    assert_eq!(s.send(Tick), Ok(Some(1)));
    assert_eq!(s.send(Yield), Ok(Some(0)));
    assert_eq!(s.send(Kill(0)), Err(Error::WrongState));
    assert_eq!(s.state(0), Some(State::Running));
}
#[test]
fn custom_creation_rejection_returns_the_stack() {
    struct Admission;
    type S = Multi<1, 2, true>;
    impl Handler<S, Create> for Admission {
        fn run(s: &mut S, e: Create) -> Outcome {
            if e.1 == 0 {
                return Err(Error::InvalidLevel);
            }
            Higher::run(s, e)
        }
    }
    schedule_profile!(Selected{Create=>Admission});
    let mut c = Controller::<_, Exact, 1, 2, true, _, ()>::assemble(
        Allocator::new(Fixed::<64>::new(1)),
        Assembler::<_, Selected>::new(S::new(1)),
    );
    assert_eq!(c.create(64, 0, |_| Some(0)), Err(Failure::NotRunnable));
    assert!(c.get(0).is_none());
    assert_eq!(c.create(64, 1, |_| Some(0)), Ok(0));
}
