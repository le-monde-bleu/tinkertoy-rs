#![forbid(unsafe_code)]
use std::collections::VecDeque;
use tinkertoy_rs::{
    controller::Failure,
    memory::{Block, Book, Buddy, FreeList},
    scheduler::{
        assembly::{Lazy, Order, PolicyMaker},
        Event, Fits, Linked, Multi, Ready, RoundRobin, State,
    },
};
use tt_resource_guards::{CheckedBook, CheckedReady, Tasks};
type Queue = Linked<2, 1>;
struct Levels;
impl PolicyMaker for Levels {
    fn create(&mut self, _: usize) -> Order {
        |_, _, _| false
    }
}
#[derive(Default)]
struct Bad<const MODE: u8>(Queue, usize);
impl<const M: u8> Fits<2, 1> for Bad<M> {}
impl<const M: u8> Ready for Bad<M> {
    fn push(&mut self, l: usize, id: usize, b: Order) {
        if M == 1 && self.1 == 1 {
            return;
        }
        self.1 += 1;
        self.0.push(l, id, b)
    }
    fn top(&self) -> Option<(usize, usize)> {
        self.0.top()
    }
    fn remove(&mut self, l: usize, id: usize) {
        if M != 2 && self.0.top() == Some((l, id)) {
            self.0.remove(l, id);
            self.1 -= 1
        }
    }
}
fn run<Q: Fits<2, 1>>(queue: Q, ops: &[Event]) {
    use Event::*;
    use State::*;
    let mut s = Multi::<2, 1, false, RoundRobin, _>::assemble(2, RoundRobin, queue);
    let mut states = [Vacant; 2];
    let mut running = None;
    let mut pending = VecDeque::new();
    for (step, &op) in ops.iter().enumerate() {
        let ok = match op {
            Create(i, _) if states[i] == Vacant => {
                pending.push_back(i);
                states[i] = State::Ready;
                true
            }
            Wake(i) if states[i] == Blocked => {
                pending.push_back(i);
                states[i] = State::Ready;
                true
            }
            Kill(i) if matches!(states[i], Blocked | State::Ready) => {
                pending.retain(|&id| id != i);
                states[i] = Vacant;
                true
            }
            Yield => {
                if let Some(i) = running.take() {
                    pending.push_back(i);
                    states[i] = State::Ready
                }
                true
            }
            Terminate | Block if running.is_some() => {
                states[running.take().unwrap()] = if op == Block { Blocked } else { Vacant };
                true
            }
            _ => false,
        };
        if running.is_none() {
            running = pending.pop_front();
            if let Some(i) = running {
                states[i] = Running
            }
        }
        let res = s.handle(op);
        assert_eq!(res.is_ok(), ok, "{step} {ops:?}");
        assert_eq!(s.current(), running, "{step} {ops:?}");
        for (i, &expected) in states.iter().enumerate() {
            assert_eq!(s.state(i), Some(expected), "{step} {ops:?}");
        }
    }
}
#[test]
fn bounded_reference() {
    use Event::*;
    let alphabet = [
        Create(0, 0),
        Create(1, 0),
        Wake(0),
        Wake(1),
        Kill(0),
        Kill(1),
        Yield,
        Block,
        Terminate,
    ];
    let depth = if cfg!(miri) { 2 } else { 5 };
    for mut word in 0..9usize.pow(depth) {
        let mut ops = [Yield; 5];
        for op in &mut ops[..depth as usize] {
            *op = alphabet[word % 9];
            word /= 9
        }
        let ops = &ops[..depth as usize];
        run(CheckedReady::new(Queue::default()), ops);
        run(CheckedReady::new(Lazy::new(Levels)), ops);
        run(CheckedReady::new(Bad::<1>::default()), ops);
        run(CheckedReady::new(Bad::<2>::default()), ops);
    }
    println!("depth={depth} words={} backends=4", 9usize.pow(depth));
}
#[test]
fn q1_boundary() {
    use Event::*;
    let seq = [Create(0, 0), Create(1, 0), Yield, Yield];
    let mut raw = Multi::<2, 1, false, RoundRobin, _>::assemble(2, RoundRobin, Bad::<1>::default());
    for e in seq {
        raw.handle(e).unwrap();
    }
    assert_eq!(raw.current(), Some(1)); // 0 was lost when both were enqueued during rotation
    assert_eq!(raw.state(0), Some(State::Ready));
    run(CheckedReady::new(Bad::<1>::default()), &seq);
    let mut q = CheckedReady::<_, 2, 1>::new(Bad::<1>::default());
    for i in 0..2 {
        q.push(0, i, |_, _, _| false);
    }
    assert!(!q.degraded());
    q.remove(0, 0);
    assert!(q.degraded());
    assert_eq!(q.top(), Some((0, 1)));
}
#[test]
fn q2_stale() {
    use Event::*;
    let mut raw = Multi::<2, 1, false, RoundRobin, _>::assemble(2, RoundRobin, Bad::<2>::default());
    raw.handle(Create(0, 0)).unwrap();
    assert_eq!(raw.handle(Block), Ok(Some(0)));
    run(
        CheckedReady::new(Bad::<2>::default()),
        &[
            Create(0, 0),
            Block,
            Wake(0),
            Terminate,
            Create(0, 0),
            Create(1, 0),
            Kill(1),
            Create(1, 0),
            Yield,
        ],
    );
}
fn lifecycle<B: Book>(b: B) {
    let mut t = Tasks::new(b, 128).unwrap();
    let mut count = 0;
    let p = t.create(64, 1, |a| Some(a.offset())).unwrap();
    assert_eq!(t.create(64, 3, |_| None), Err(Failure::InvalidEntry));
    let c = t
        .create(64, 3, |a| {
            assert_eq!(a.offset(), 64);
            Some(64)
        })
        .unwrap();
    assert_eq!(t.current(), Some(c));
    assert_eq!(t.kill(c, |_| panic!()), Err(Failure::NotRunnable));
    t.block().unwrap();
    assert_eq!(t.current(), Some(p));
    t.kill(c, |_| count += 1).unwrap();
    assert_eq!(t.kill(c, |_| panic!()), Err(Failure::NotFound));
    let n = t
        .create(64, 3, |a| {
            assert_eq!(a.offset(), 64);
            Some(64)
        })
        .unwrap();
    assert_eq!(n.slot(), c.slot());
    assert_ne!(n, c);
    t.block().unwrap();
    assert!(t.wake(c).is_err() && t.kill(c, |_| panic!()).is_err());
    t.wake(n).unwrap();
    assert_eq!(t.current(), Some(n));
    t.exit_on_kernel_stack(|_| count += 1).unwrap();
    assert_eq!(t.current(), Some(p));
    assert_eq!(count, 2);
    t.exit_on_kernel_stack(|_| count += 1).unwrap();
    assert_eq!(count, 3);
    assert!(t.exit_on_kernel_stack(|_| panic!()).is_err());
    assert!(t.create(128, 1, |_| Some(0)).is_ok());
}
#[test]
fn t2_free_list() {
    lifecycle(FreeList::<2>::new(128))
}
#[test]
fn t2_buddy() {
    lifecycle(Buddy::<1>::new(64, 2))
}
#[test]
fn t2_foreign() {
    let mut a = Tasks::new(FreeList::<2>::new(128), 128).unwrap();
    let mut b = Tasks::new(FreeList::<2>::new(128), 128).unwrap();
    let x = a.create(64, 1, |_| Some(0)).unwrap();
    let y = b.create(64, 1, |_| Some(0)).unwrap();
    b.block().unwrap();
    assert!(b.kill(x, |_| panic!()).is_err());
    b.wake(y).unwrap();
}
struct Banks(FreeList<1>, FreeList<1>);
impl Book for Banks {
    fn take(&mut self, n: usize) -> Option<Block> {
        self.0.take(n).or_else(|| self.1.take(n))
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        self.0.put(b)
    }
}
#[test]
fn t1_overlap() {
    let mut t = Tasks::new(Banks(FreeList::new(64), FreeList::new(64)), 128).unwrap();
    let p = t.create(64, 1, |_| Some(0)).unwrap();
    assert_eq!(
        t.create(64, 3, |_| panic!("overlap reached frame builder")),
        Err(Failure::NoStack)
    );
    assert_eq!(t.current(), Some(p));
    t.exit_on_kernel_stack(|_| {}).unwrap();
    assert_eq!(t.create(64, 3, |_| panic!()), Err(Failure::NoStack));
}
struct Reject(FreeList<2>);
impl Book for Reject {
    fn take(&mut self, n: usize) -> Option<Block> {
        self.0.take(n)
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        Err(b)
    }
}
#[test]
fn t2_quarantine() {
    let mut b = CheckedBook::<_, 2>::new(Reject(FreeList::new(128)), 128, 8);
    let x = b.take(64).unwrap();
    b.put(x).unwrap();
    assert!(b.quarantined() && b.live() == 0 && b.take(64).is_none());
    let mut t = Tasks::new(Reject(FreeList::new(128)), 128).unwrap();
    assert_eq!(t.create(64, 1, |_| None), Err(Failure::InvalidEntry));
    assert_eq!(t.current(), None);
    assert_eq!(t.create(64, 1, |_| Some(0)), Err(Failure::NoStack));
}
