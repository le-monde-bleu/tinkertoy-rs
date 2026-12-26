// Compile the real dispatcher with the two ways to retire a child.
#[cfg(not(feature = "parent-kill"))]
include!("system.rs");
#[cfg(feature = "parent-kill")]
lifecycle! {
 memory: free_list, constant(8), ready: lazy, drop, 4, round_robin, true,
 events: Higher, Balance, Keep, Balance, countdown(2),
 task: packed, checked, count, kill
}
fn trap(state: &mut State, n: u8, a: u32) -> Option<u32> {
    let caller = state.current();
    let ctx = Context {
        current: caller,
        offset: SLOT - 64,
        sp: 0,
        read: || None,
    };
    let action = state.handle(ctx, Trap::Service(n + 16), a);
    match action {
        Action::Retire(next) => {
            assert!(!KILL && caller == 1 && next == 0 && state.0.get(1).is_none());
            None
        }
        Action::Discard { slot, next } => {
            assert!(KILL && slot == 1 && caller == 0 && next == 0 && state.0.get(1).is_none());
            Some(0)
        }
        Action::Restart { slot, next, result } => {
            assert_eq!((slot, next, result), (1, 1, 1));
            Some(result)
        }
        Action::Run(next, v) => {
            assert_eq!(state.current(), next);
            assert!(state.0.get(caller).is_some());
            Some(v)
        }
        _ => unreachable!(),
    }
}
#[test]
fn six_incarnations() {
    let mut s = State::boot();
    for generation in 1..=6 {
        assert_eq!(trap(&mut s, 8, 1), Some(1));
        assert_eq!(s.current(), 1);
        assert_eq!(trap(&mut s, 10, 0), Some(0));
        assert_eq!(s.current(), 0);
        assert_eq!(trap(&mut s, 8, 1), Some(u32::MAX));
        assert_eq!(trap(&mut s, 11, 0), Some(1));
        assert_eq!(s.current(), 1);
        assert_eq!(trap(&mut s, 15, 0), Some(0));
        if KILL {
            assert_eq!(trap(&mut s, 10, 0), Some(0));
            assert_eq!(s.current(), 0);
            assert_eq!(trap(&mut s, 2, 0), Some(0));
        } else {
            assert_eq!(trap(&mut s, 2, 0), None);
        }
        assert_eq!(s.current(), 0);
        assert!(s.0.get(1).is_none());
        assert_eq!(s.1, generation);
    }
}
use tinkertoy_rs::memory::{Block as MemoryBlock, Book, FreeList as PlainBook};
#[test]
fn failed_initialization_rolls_back() {
    let mut s = State::boot();
    assert_eq!(trap(&mut s, 8, 0), Some(u32::MAX));
    assert_eq!(s.current(), 0);
    assert!(s.0.get(1).is_none());
    assert_eq!(trap(&mut s, 8, 1), Some(1));
}
#[test]
fn wrong_extent() {
    let mut b = ::guards::CheckedBook::<_, 4>::new(PlainBook::<4>::new(4096), 4096, 8);
    let live = b.take(1024).unwrap();
    let other = PlainBook::<4>::new(4096).take(512).unwrap();
    assert!(b.put(other).is_err());
    assert_eq!(b.live(), 1);
    assert!(b.put(live).is_ok());
    assert_eq!(b.live(), 0);
}
struct Alias;
impl Book for Alias {
    fn take(&mut self, size: usize) -> Option<MemoryBlock> {
        PlainBook::<4>::new(4096).take(size)
    }
    fn put(&mut self, _: MemoryBlock) -> Result<(), MemoryBlock> {
        Ok(())
    }
}
#[test]
fn overlapping_proposal_quarantines() {
    let mut b = ::guards::CheckedBook::<_, 4>::new(Alias, 4096, 8);
    let live = b.take(1024).unwrap();
    assert!(b.take(1024).is_none() && b.quarantined());
    assert!(b.put(live).is_ok());
    assert!(b.take(1024).is_none());
}
