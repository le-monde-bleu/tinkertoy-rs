#![forbid(unsafe_code)]
use station_tasks::System as Station;
use tt_dispatch::{Action::*, Request::*, *};

#[test]
fn application_order_and_restart() {
    let mut r = Router::<Station>::boot();
    let n = count::<Station>();
    for epoch in 1..=4 {
        let mut order: Vec<usize> = (1..n).collect();
        order.sort_by_key(|&id| std::cmp::Reverse(Station::TASKS[id].priority));
        for i in 1..n {
            assert_eq!(r.dispatch(0, Service(32 + i as u8), 0), (0, 0));
            assert_eq!(r.dispatch(0, Service(32 + i as u8), 0), (0, DENIED));
        }
        let mut current = r.dispatch(0, Service(16), 0).0;
        for &id in &order {
            assert_eq!(current, id);
            let tag = u32::from_be_bytes([id as u8, epoch, 0x3a, 0x7c]);
            let (next, reply) = r.dispatch(id, Service(17), tag);
            assert_eq!(reply, tag);
            assert_eq!(r.dispatch(id, Service(17), tag), (id, DENIED));
            current = next;
        }
        assert_eq!(current, 0);
        for (i, id) in order.into_iter().enumerate() {
            assert_eq!(r.dispatch(0, Service(18), i as u32), (0, id as u32));
        }
    }
}
fn parked(_: &mut dyn Services) -> ! {
    unreachable!()
}
struct Graph;
struct Policy;
struct Hook;
impl System for Graph {
    type Map = Policy;
    type Hook = Hook;
    const TASKS: &'static [Task] = &[
        Task {
            entry: None,
            priority: 1,
            stack: 1024,
            ready: true,
        },
        Task {
            entry: Some(parked),
            priority: 0,
            stack: 512,
            ready: false,
        },
        Task {
            entry: Some(parked),
            priority: 2,
            stack: 768,
            ready: true,
        },
    ];
    const TIMER: bool = true;
    const TABLE: &'static [Binding] = &[
        Binding(Service(18), 1, Wake(1)),
        Binding(Service(19), 7, Park),
        Binding(Service(20), 7, Local),
        Binding(Tick, 7, Choose),
        Binding(Service(21), 6, Wake(0)),
    ];
    fn init() -> (Policy, Hook) {
        (Policy, Hook)
    }
    fn start(_: &mut impl Input) -> ! {
        unreachable!()
    }
}
impl Mapper<Context> for Policy {
    type Next = usize;
    fn route(&mut self, _: Request, c: &mut Context) -> usize {
        assert_eq!(c.peer(), None);
        assert!(!c.is_ready(usize::MAX));
        c.argument(0).unwrap() as usize
    }
}
impl Injector<Policy, usize> for Hook {
    fn inject(&mut self, _: &mut Policy, _: usize, n: &mut usize) {
        if *n == 99 {
            *n = usize::MAX;
        }
    }
}

#[test]
fn no_partial_ready_commit() {
    let mut r = Router::<Graph>::boot();
    for bad in [3, 8, 99] {
        assert_eq!(r.dispatch(0, Service(18), bad), (0, DENIED));
        assert_eq!(r.dispatch(0, Tick, 1), (0, DENIED));
    }
    assert_eq!(r.dispatch(0, Tick, 2), (2, 0));
    assert_eq!(r.dispatch(2, Service(18), 1), (2, DENIED));
    assert_eq!(r.dispatch(2, Service(20), 0), (2, DENIED));
    assert_eq!(r.dispatch(2, Service(19), 2), (2, DENIED));
    assert_eq!(r.dispatch(2, Service(19), 0), (0, 0));
    assert_eq!(r.dispatch(0, Service(19), 1), (0, DENIED));
    assert_eq!(r.dispatch(0, Service(18), 1), (1, 0));
    assert_eq!(r.dispatch(1, Service(19), 0), (0, 0));
    assert_eq!(r.dispatch(0, Tick, 1), (0, DENIED));
    assert_eq!(r.dispatch(usize::MAX, Tick, 0), (usize::MAX, DENIED));
}

#[test]
fn arbitrary_wake_and_irq() {
    let mut r = Router::<Graph>::boot();
    assert_eq!(r.dispatch(0, Service(19), 2), (2, 0));
    assert_eq!(r.dispatch(2, Tick, 0), (2, DENIED));
    assert_eq!(r.dispatch(2, Service(21), 0), (0, 0));
    assert_eq!(r.dispatch(0, Service(18), 1), (1, 0));
    assert_eq!(r.dispatch(1, Tick, 2), (2, 0));
}

fn boundary<const F: usize, const A: usize>() {
    for (base, len) in [(16, 512), (544, 768), (1328, 1024)] {
        let w = tt_startup::Window::<F, A>::new(base, len);
        let end = base + len;
        for x in [
            base - 1,
            base,
            base + 1,
            end - F,
            end - F + 1,
            end,
            usize::MAX,
        ] {
            assert_eq!(w.frame(x), x >= base && x <= end - F && x % A == 0);
        }
        assert!(w.payload(base, base + F, len - F));
        assert!(!w.payload(base, base + F - 1, 1));
        assert!(!w.payload(base, end, 1));
        assert!(!w.payload(base, usize::MAX, 1));
        assert!(!w.payload(base - 1, base + F, 1));
        assert!(!tt_startup::Window::<F, A>::new(usize::MAX - 7, len).frame(base));
    }
}
#[test]
fn stack_frame_and_payload_bounds() {
    boundary::<64, 8>();
    boundary::<44, 4>();
}
