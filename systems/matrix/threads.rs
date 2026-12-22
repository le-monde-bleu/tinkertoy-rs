use super::*;
use tt_memory::memory::{Allocator, Constant};
use tt_scheduler::scheduler::{Multi, RoundRobin};
use tt_task::controller::Controller;

#[cfg(feature = "packed")]
type Attr = tt_task::attributes::Packed;
#[cfg(all(feature = "attributes", not(feature = "packed")))]
type Attr = tt_task::task::Attributes;
#[cfg(not(any(feature = "attributes", feature = "packed")))]
type Attr = ();
#[cfg(not(feature = "untimed"))]
type Budget = u16;
#[cfg(feature = "untimed")]
type Budget = ();
#[cfg(feature = "sparse")]
extern crate alloc;
#[cfg(feature = "sparse")]
use {
    alloc::boxed::Box,
    tt_scheduler::scheduler::sparse::{Ordered, Policy, Sparse},
};
#[cfg(feature = "sparse")]
type Queue = Sparse<fn(usize) -> Box<dyn Policy>>;
#[cfg(all(not(feature = "sparse"), feature = "linked"))]
type Queue = tt_scheduler::scheduler::Linked<3, 1>;
#[cfg(not(any(feature = "linked", feature = "sparse")))]
type Queue = tt_scheduler::scheduler::assembly::Fifo<3>;
type Scheduler = Multi<3, 1, false, RoundRobin, Queue, usize, Budget>;
fn scheduler() -> Scheduler {
    #[cfg(not(feature = "untimed"))]
    let q = if cfg!(feature = "one") {
        1
    } else if cfg!(feature = "four") {
        4
    } else {
        2
    };
    #[cfg(feature = "sparse")]
    {
        fn make(_: usize) -> Box<dyn Policy> {
            Box::new(Ordered::new(|_, _| false))
        }
        let queue: Queue = if cfg!(feature = "retain") {
            Sparse::retained(make)
        } else {
            Sparse::new(make)
        };
        #[cfg(feature = "untimed")]
        return Scheduler::with_storage((), RoundRobin, queue);
        #[cfg(not(feature = "untimed"))]
        return Scheduler::with_storage(q, RoundRobin, queue);
    }
    #[cfg(all(feature = "linked", not(feature = "sparse"), not(feature = "untimed")))]
    return Scheduler::new(q);
    #[cfg(all(feature = "linked", not(feature = "sparse"), feature = "untimed"))]
    unreachable!();
    #[cfg(not(any(feature = "linked", feature = "sparse")))]
    {
        #[cfg(feature = "untimed")]
        return Scheduler::with_storage((), RoundRobin, Queue::default());
        #[cfg(not(feature = "untimed"))]
        return Scheduler::with_storage(q, RoundRobin, Queue::default());
    }
}
// Logical offsets exclude the per-stack boot headers. Never infer the
// physical stack from a task ID, since FreeList may reuse any vacant slot.
#[cfg(feature = "freelist")]
type Book = tt_memory::memory::FreeList<3>;
#[cfg(not(feature = "freelist"))]
type Book = tt_memory::memory::Fixed<1024>;
type Tasks = Controller<Book, Constant<8>, 3, 1, false, Scheduler, Attr>;
pub struct Engine(Tasks);
impl Engine {
    fn spawn(&mut self, entry: usize) {
        self.0
            .create(1024, 0, |b| {
                let base = board::base(b.offset() / 1024);
                Some(b.offset() + board::frame(base + 1024, entry) - base)
            })
            .unwrap();
    }
    pub fn start(tops: [usize; 3]) -> (Self, usize) {
        #[cfg(feature = "freelist")]
        let book = Book::new(3 * 1024);
        #[cfg(not(feature = "freelist"))]
        let book = Book::new(3);
        let mut e = Self(Tasks::assemble(Allocator::new(book), scheduler()));
        e.spawn(driver as usize);
        let initial = tops[0] - 1024 + e.0.get(0).unwrap().stack.sp;
        (e, initial)
    }
    pub fn step(&mut self, sp: usize, code: u8, a: usize, f: &mut Frame) -> usize {
        let id = self.0.current().unwrap();
        let offset = self.0.get(id).unwrap().stack.allocation.offset();
        let base = board::base(offset / 1024);
        assert!(sp >= base && sp + 64 <= base + 1024);
        self.0.save_current(offset + sp - base).unwrap();
        match code {
            1 => {
                assert!((1..=3).contains(&a));
                self.spawn(entries()[a]);
                f.reply(0)
            }
            2 => {
                assert_ne!(id, 0);
                self.0.terminate().unwrap()
            }
            6 => self.0.tick(),
            9 => {
                assert_eq!(id, 0);
                let busy = self.0.get(1).is_some() || self.0.get(2).is_some();
                f.reply(busy as u32);
                if busy {
                    self.0.yield_now()
                }
            }
            _ => unreachable!(),
        }
        let t = self.0.get(self.0.current().unwrap()).unwrap();
        core::hint::black_box(&t.properties);
        let start = t.stack.allocation.offset();
        board::base(start / 1024) + (t.stack.sp - start)
    }
}
pub(super) fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
