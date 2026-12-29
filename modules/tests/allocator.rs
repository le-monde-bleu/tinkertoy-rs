#![no_std]
#![forbid(unsafe_code)]
use core::cell::Cell;
use tt_modules::{
    memory::*,
    task::{reserve, Controller, CreateError, Packed, State, Task},
};

// Independent two-interval implementation: no Book, Extent or built-in Block.
struct Pair([Cell<bool>; 2]);
struct Ticket<'a>(&'a Cell<bool>);
impl Drop for Ticket<'_> {
    fn drop(&mut self) {
        assert!(self.0.replace(false));
    }
}
impl Allocate for Pair {
    type Block<'a> = Ticket<'a>;
    fn allocate(&self, n: usize) -> Option<Ticket<'_>> {
        if n != 32 {
            return None;
        }
        let busy = self.0.iter().find(|v| !v.get())?;
        busy.set(true);
        Some(Ticket(busy))
    }
    fn free<'a>(&self, t: Ticket<'a>) -> Result<(), Ticket<'a>>
    where
        Self: 'a,
    {
        if self.0.iter().any(|v| core::ptr::eq(v, t.0)) {
            drop(t);
            Ok(())
        } else {
            Err(t)
        }
    }
}
fn lifecycle<A: Allocate>(a: &A) {
    let mut c = Controller::<_, 3>::default();
    let build = |slot| {
        Ok(Task::new(
            reserve(a, slot, 32).ok_or(())?,
            Packed::new(slot, 1, State::Ready).unwrap(),
            (),
        ))
    };
    assert_eq!(c.create(build, |_, _| false), Err(CreateError::Rejected));
    for i in 0..2 {
        assert_eq!(c.create(build, |_, _| true), Ok(i));
    }
    assert_eq!(c.create(build, |_, _| true), Err(CreateError::Init(())));
    assert!(c.get(2).is_none());
    assert!(c.retire(0, |_, _| false, |_| panic!()).is_err());
    assert!(a.allocate(32).is_none());
    c.retire(0, |_, _| true, drop).unwrap();
    assert_eq!(c.create(build, |_, _| true), Ok(0));
    drop(c);
    let x = a.allocate(32).unwrap();
    let y = a.allocate(32).unwrap();
    assert!(a.free(x).is_ok() && a.free(y).is_ok());
}
pub fn verify() {
    lifecycle(&Pair([Cell::new(false), Cell::new(false)]));
    lifecycle(&Allocator::<_, Exact>::new(Fixed::<32>::new(2)));
    lifecycle(&Allocator::<_, Exact>::new(Fast::<32>::new(2)));
    lifecycle(&Allocator::<_, Exact>::new(FreeList::<2>::new(64)));
    lifecycle(&Allocator::<_, Exact>::new(Buddy::<1>::new(32, 2)));
}
#[test]
fn replace_allocator() {
    verify()
}
