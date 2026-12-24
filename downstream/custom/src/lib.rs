#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{Program, Ready, TaskId, Thread};

struct Queue<'a> {
    slots: [Option<TaskId<'a>>; 2],
    len: usize,
}
impl<'a> Queue<'a> {
    fn push(&mut self, id: TaskId<'a>) {
        self.slots[self.len] = Some(id);
        self.len += 1;
    }
    fn pop(&mut self) -> TaskId<'a> {
        self.len -= 1;
        self.slots[self.len].take().unwrap()
    }
}
fn choose(r: Ready<'_>) -> TaskId<'_> {
    let mut q = Queue {
        slots: [None; 2],
        len: 0,
    };
    for i in [1, 0] {
        if let Some(id) = r.get(i) {
            q.push(id);
        }
    }
    q.pop()
}

#[cfg(feature = "pool")]
mod memory {
    use tt_foundation::grant::{with_pool, Candidate, Placement, View};
    struct High;
    impl Placement for High {
        fn suggest(v: View<'_>, length: usize) -> Option<Candidate> {
            let end = v.occupied().next().map_or(v.capacity(), |b| b.start);
            let start = end.checked_sub(length)?;
            Some(Candidate { start, length })
        }
    }
    #[repr(align(8))]
    struct Bytes([u8; 32]);
    #[inline(never)]
    pub fn sample() -> u8 {
        let mut buf = Bytes([0; 32]);
        with_pool::<1, _>(&mut buf.0, |mut p| {
            #[cfg(feature = "first")]
            type Policy = tt_policies::FirstFit;
            #[cfg(not(feature = "first"))]
            type Policy = High;
            let grant = p.allocate::<Policy>(core::hint::black_box(8), 8).unwrap();
            p.bytes(&grant)[0] = 7;
            // The entire single-slot pool expires with this scope.
        })
        .unwrap();
        core::hint::black_box(buf.0)[0]
    }
}
fn a(t: &mut Thread) {
    t.write(b"A1\n");
    #[cfg(feature = "pool")]
    if memory::sample() == 7 {
        t.write(b"LOW\n");
    } else {
        t.write(b"HIGH\n");
    }
    assert!(t.wait_tick());
    t.write(b"TICK\n");
    t.yield_now();
    t.write(b"A2\n");
}
fn b(t: &mut Thread) {
    t.write(b"B1\n");
    t.yield_now();
    t.write(b"B2\n");
}
pub fn program() -> Program {
    #[cfg(feature = "standard")]
    let policy = tt_foundation::rotate;
    #[cfg(not(feature = "standard"))]
    let policy = choose;
    Program::Scheduled([a, b], policy)
}
