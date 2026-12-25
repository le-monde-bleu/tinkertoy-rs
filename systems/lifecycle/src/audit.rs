//! Host trap model. This does not execute machine instructions.
use super::*;
use crate::probe::{log, LOG};
use tinkertoy_rs::memory::{Block, Book, FreeList};

fn trap(state: &mut State, code: u32, arg: usize) -> Option<u32> {
    let caller = state.current();
    let sp = state.resume();
    assert_eq!(sp, base(caller) + SLOT - 64);
    log(format!("trap:{caller}/{code}"));
    let result = state.dispatch(sp, code, arg);
    if result.is_some() {
        assert!(state.0.get(caller).is_some(), "reply to retired caller");
        log(format!("reply:{caller}/{code}"));
    }
    result
}
#[test]
fn six_incarnations() {
    let (mut s, _) = State::new();
    for generation in 1..=6 {
        LOG.with(|v| v.borrow_mut().clear());
        assert_eq!(trap(&mut s, 8, entry_for(1)), Some(1));
        assert_eq!(s.current(), 1);
        assert_eq!(trap(&mut s, 10, 0), Some(0));
        assert_eq!(s.current(), 0);
        assert_eq!(trap(&mut s, 8, entry_for(1)), Some(u32::MAX));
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
        let trace = LOG.with(|v| v.borrow().join(" "));
        let tail = if KILL {
            "reply:1/10 trap:0/2 released:1 reply:0/2"
        } else {
            "reply:1/15 trap:1/2 released:1"
        };
        assert!(trace.ends_with(tail), "{trace}");
        assert_eq!(trace.matches("released:1").count(), 1);
        println!("instance={generation} {trace}");
    }
}
#[test]
fn failed_initialization_rolls_back() {
    let (mut s, _) = State::new();
    assert_eq!(trap(&mut s, 8, 0), Some(u32::MAX));
    assert_eq!(s.current(), 0);
    assert!(s.0.get(1).is_none());
    assert_eq!(trap(&mut s, 8, entry_for(1)), Some(1));
}
#[test]
fn wrong_extent() {
    let mut b = ::guards::CheckedBook::<_, 4>::new(FreeList::<4>::new(4096), 4096, 8);
    let live = b.take(1024).unwrap();
    let other = FreeList::<4>::new(4096).take(512).unwrap();
    assert!(b.put(other).is_err());
    assert_eq!(b.live(), 1);
    assert!(b.put(live).is_ok());
    assert_eq!(b.live(), 0);
}
struct Alias;
impl Book for Alias {
    fn take(&mut self, size: usize) -> Option<Block> {
        FreeList::<4>::new(4096).take(size)
    }
    fn put(&mut self, _: Block) -> Result<(), Block> {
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
