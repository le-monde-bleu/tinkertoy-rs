//! R30: provider substitutions at public Rust boundaries. No machine memory touched.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::{Controller, Failure},
    memory::{Allocator, Block, Book, Constant, FreeList},
    scheduler::{Event, Fits, Linked, Multi, Ready, RoundRobin, State},
};

// The same caller for each variant. 1 silently drops, 2 keeps a stale entry.
#[derive(Default)]
struct Store<const FAULT: u8>(Linked<2, 1>);
impl<const F: u8> Fits<2, 1> for Store<F> {}
impl<const F: u8> Ready for Store<F> {
    fn push(&mut self, l: usize, id: usize, before: fn(usize, usize, usize) -> bool) {
        if F != 1 {
            self.0.push(l, id, before);
        }
    }
    fn top(&self) -> Option<(usize, usize)> {
        self.0.top()
    }
    fn remove(&mut self, l: usize, id: usize) {
        if F != 2 {
            self.0.remove(l, id);
        }
    }
}

fn schedule<const F: u8>(events: &[Event]) -> Vec<(Option<usize>, State)> {
    let mut s = Multi::<2, 1, false, RoundRobin, _>::assemble(2, RoundRobin, Store::<F>::default());
    events
        .iter()
        .map(|&e| {
            let current = s.handle(e).unwrap();
            assert_eq!(s.current(), current);
            (current, s.state(0).unwrap())
        })
        .collect()
}

#[test]
fn q1_accepted_but_missing() {
    let trace = [Event::Create(0, 0)];
    let correct = schedule::<0>(&trace);
    let faulty = schedule::<1>(&trace);
    assert_eq!(correct, [(Some(0), State::Running)]);
    assert_eq!(faulty, [(None, State::Ready)]);
    println!("Q1 Create(0) valid={correct:?} drop={faulty:?}");
}
#[test]
fn q2_consumed_entry_selects_blocked_task() {
    let trace = [Event::Create(0, 0), Event::Block];
    let correct = schedule::<0>(&trace);
    let faulty = schedule::<2>(&trace);
    assert_eq!(correct[0], faulty[0]);
    assert_eq!(correct[1], (None, State::Blocked));
    assert_eq!(faulty[1], (Some(0), State::Running));
    println!("Q2 Create(0) Block valid={correct:?} stale={faulty:?}");
    let ok = schedule::<0>(&[
        Event::Create(0, 0),
        Event::Block,
        Event::Wake(0),
        Event::Yield,
        Event::Terminate,
        Event::Create(0, 0),
    ]);
    assert_eq!(
        ok[2..],
        [
            (Some(0), State::Running),
            (Some(0), State::Running),
            (None, State::Vacant),
            (Some(0), State::Running)
        ]
    );
}

// Two providers with equal total capacity. A sharded book that forgets the
// second bank's base can return two individually valid but overlapping blocks.
struct Banks<const BAD: bool> {
    first: FreeList<2>,
    second: FreeList<1>,
}
impl<const BAD: bool> Book for Banks<BAD> {
    fn take(&mut self, size: usize) -> Option<Block> {
        let found = self.first.take(size);
        if BAD && found.is_none() {
            self.second.take(size)
        } else {
            found
        }
    }
    fn put(&mut self, b: Block) -> Result<(), Block> {
        self.first.put(b).or_else(|b| self.second.put(b))
    }
}

fn ranges<const BAD: bool>() -> Vec<(usize, usize)> {
    let book = Banks::<BAD> {
        first: FreeList::new(if BAD { 64 } else { 128 }),
        second: FreeList::new(if BAD { 64 } else { 0 }),
    };
    let mut tasks = Controller::<_, Constant<8>, 2, 2, true>::new(Allocator::new(book), 2);
    let mut ranges = Vec::new();
    for _ in 0..2 {
        let result = tasks.create(64, 0, |b| {
            assert!(
                !BAD || ranges.is_empty(),
                "overlap reached frame initialization"
            );
            Some(b.offset() + 32)
        });
        if BAD && !ranges.is_empty() {
            assert_eq!(result, Err(tinkertoy_rs::controller::Failure::NoStack));
            assert!(tasks.get(1).is_none());
            break;
        }
        let id = result.unwrap();
        let b = &tasks.get(id).unwrap().stack.allocation;
        ranges.push((b.offset(), b.offset() + b.size()));
    }
    ranges
}

#[test]
fn t1_two_books_alias_without_forging_a_block() {
    let good = ranges::<false>();
    let bad = ranges::<true>();
    assert_eq!(good, [(0, 64), (64, 128)]);
    // Keep the original alias witness independently of the controller gate.
    let mut raw = Banks::<true> {
        first: FreeList::new(64),
        second: FreeList::new(64),
    };
    let raw_ranges = [0, 1].map(|_| {
        let b = raw.take(64).unwrap();
        (b.offset(), b.offset() + b.size())
    });
    assert_eq!(raw_ranges, [(0, 64), (0, 64)]);
    assert_eq!(bad, [(0, 64)]);
    println!("T1 create create valid={good:?} alias={raw_ranges:?} admitted={bad:?}");
}

#[test]
fn t2_stale_slot_kills_a_new_instance() {
    let mut tasks =
        Controller::<_, Constant<8>, 2, 2, true>::new(Allocator::new(FreeList::<2>::new(128)), 2);
    let mut create = |invalid: bool| tasks.create(64, 0, |b| (!invalid).then_some(b.offset() + 32));
    assert_eq!(create(true), Err(Failure::InvalidEntry));
    assert_eq!(create(false), Ok(0));
    let old = create(false).unwrap();
    let old_addr = tasks.get(old).unwrap().stack.allocation.offset();
    tasks.kill(old).unwrap();
    assert_eq!(tasks.kill(old), Err(Failure::NotFound));
    let new = tasks.create(64, 0, |b| Some(b.offset() + 32)).unwrap();
    assert_eq!(old, new);
    assert_eq!(tasks.get(new).unwrap().stack.allocation.offset(), old_addr);
    // Caller-held generations. No stale request reaches kill in this branch.
    let guarded = |slot, epoch, current| if epoch == current { Some(slot) } else { None };
    assert_eq!(guarded(old, 1, 2), None);
    assert!(tasks.get(new).is_some());
    assert_eq!(guarded(new, 2, 2), Some(new));
    // Raw IDs designate the current occupant. This is caller misuse, not a
    // second free of the same allocation.
    assert_eq!(tasks.kill(old), Ok(()));
    assert!(tasks.get(new).is_none());
    println!(
        "T2 rollback create0 create1 kill repeat recreate old_kill raw=removed guarded=rejected"
    );
}

#[test]
fn t2_raw_offset_has_no_epoch() {
    let mut b = FreeList::<1>::new(64);
    let old = b.take(64).unwrap().offset();
    assert_eq!(b.release_offset(old), Some(64));
    assert_eq!(b.release_offset(old), None);
    let fresh = b.take(64).unwrap();
    assert_eq!(fresh.offset(), old);
    assert_eq!(b.release_offset(old), Some(64));
    assert!(b.put(fresh).is_err());
    println!("T2 raw-offset release repeat reuse stale-release=accepted (outside Controller)");
}
