//! Resource ownership at the two new component boundaries.
#![forbid(unsafe_code)]
#[path = "../platforms/shared/buddy.rs"]
mod buddy;
use tinkertoy_rs::{
    controller::{Controller, Failure},
    memory::{Allocator, Constant, FreeList},
    task::Attributes,
};

#[test]
fn buddy_metadata_and_capacity_recover_independently() {
    let mut heap = buddy::Index::new(1024);
    let live: Vec<_> = (0..20).map(|_| heap.take(9).unwrap()).collect();
    assert_eq!(heap.take(8), None);
    for &(start, len) in &live {
        assert_eq!((start % 16, len), (0, 16));
        assert_eq!(heap.release_offset(start + 1), None);
        assert_eq!(heap.release_offset(start), Some(len));
        assert_eq!(heap.release_offset(start), None);
    }
    assert_eq!(heap.take(1025), None);
    assert_eq!(heap.take(1024), Some((0, 1024)));
    assert_eq!(heap.take(1), None);
    assert_eq!(heap.release_offset(0), Some(1024));
}

#[test]
fn reject_then_retire_exactly_once() {
    let mut tasks = Controller::<FreeList<2>, Constant<8>, 2, 2, true>::new(
        Allocator::new(FreeList::new(128)),
        2,
    );
    let mut retired = Vec::new();
    assert_eq!(
        tasks.create_initialized(64, 0, |_, _| None),
        Err(Failure::InvalidEntry)
    );
    assert_eq!(tasks.current(), None);
    for _ in 0..6 {
        let parent = tasks.create(64, 1, |b| Some(b.offset() + 32)).unwrap();
        let other = tasks.create(64, 0, |b| Some(b.offset() + 32)).unwrap();
        assert_eq!((parent, other), (0, 1));
        tasks
            .kill_with(other, |t: Attributes| retired.push(t.id))
            .unwrap();
        assert_eq!(tasks.kill_with(other, |_| panic!()), Err(Failure::NotFound));
        tasks
            .terminate_with(|t: Attributes| retired.push(t.id))
            .unwrap();
        assert_eq!(
            tasks.terminate_with(|_| panic!()),
            Err(Failure::NotRunnable)
        );
    }
    assert_eq!(retired, [1, 0].repeat(6));
}
