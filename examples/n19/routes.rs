//! Exercise both machine lookup and the generic reference against the same inputs.
#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Callers::*, Request::*, *};

struct Graph<const N: usize, const RANGE: bool>;
struct Policy;
struct Hook;
fn unused(_: &mut dyn Services) -> ! {
    unreachable!()
}
impl<const N: usize, const RANGE: bool> System for Graph<N, RANGE> {
    type Map = Policy;
    type Hook = Hook;
    const TIMER: bool = true;
    const RX: bool = true;
    const TASKS: &'static [Task] = &{
        let mut tasks = [Task {
            entry: Some(unused),
            stack: 512,
            priority: 0,
            ready: false,
        }; N];
        tasks[0].entry = None;
        tasks[0].ready = true;
        tasks
    };
    const TABLE: &'static [Binding] = &[
        Binding::new(Tick, All, Choose),
        Binding::new(Receive, All, Local),
        Binding(
            Service(16),
            1,
            if RANGE {
                WakeIn(1, N)
            } else if N == 2 {
                WakePeer
            } else {
                Wake((N - 1) as u8)
            },
        ),
        Binding::new(Service(17), All, Park),
        Binding::new(Service(18), Tasks(&[0, N - 1]), Local),
        Binding::new(Service(19), Tasks(&[N - 1]), Wake(0)),
        Binding(Service(20), 1, Choose),
    ];
    fn init() -> (Policy, Hook) {
        (Policy, Hook)
    }
    fn start(_: &mut impl Input) -> ! {
        unreachable!()
    }
}

impl<const B: usize> Mapper<Context<B>> for Policy {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context<B>) -> usize {
        let arg = c.argument(0).unwrap();
        if arg == 99 {
            c.reply(DENIED)
        } else if r == Receive {
            c.reply(c.caller() as u32);
            return c.caller();
        } else if r == Service(18) {
            c.reply(71)
        } else {
            c.reply(c.is_ready(arg as usize) as u32)
        }
        arg as usize
    }
}
impl Injector<Policy, usize> for Hook {
    fn inject(&mut self, _: &mut Policy, _: usize, id: &mut usize) {
        if *id == 98 {
            *id = usize::MAX;
        }
    }
}
fn exercise<const N: usize, const B: usize, const RANGE: bool>() {
    let mut plain = Router::<Graph<N, RANGE>, B>::boot();
    let mut entry = Router::<Graph<N, RANGE>, B, 7>::boot();
    let last = N - 1;
    let mut call = |i, r, arg| {
        let reference = plain.dispatch(i, r, arg);
        let result = entry.dispatch(i, r, arg);
        assert_eq!(result, reference);
        result
    };
    for bad in [98, 99, N as u32, u32::MAX] {
        assert_eq!(call(0, Service(16), bad), (0, DENIED));
        assert_eq!(call(last, Tick, 0), (last, DENIED));
    }
    for _ in 0..3 {
        assert_eq!(call(0, Service(16), last as u32), (last, 1));
        assert_eq!(call(0, Service(16), last as u32), (0, DENIED));
        assert_eq!(call(last, Service(20), 0), (last, DENIED));
        assert_eq!(call(last, Receive, 0), (last, last as u32));
        assert_eq!(call(last, Service(18), 0), (last, DENIED));
        assert_eq!(call(last, Service(18), last as u32), (last, 71));
        assert_eq!(call(0, Service(17), last as u32), (last, 1));
        assert_eq!(call(last, Service(17), 0), (last, DENIED));
        assert_eq!(call(last, Service(19), 0), (0, 1));
        assert_eq!(call(last, Service(17), 98), (last, DENIED));
        assert_eq!(call(last, Service(17), 0), (0, 1));
    }
    for i in 0..=N {
        assert_eq!(call(i, Unknown, 0), (i, DENIED));
        for r in [
            Tick,
            Receive,
            Service(16),
            Service(17),
            Service(18),
            Service(19),
            Service(20),
        ] {
            for target in [0, 1, last, N, 98, 99] {
                call(i, r, target as u32);
            }
        }
    }
}
#[test]
fn peer() {
    exercise::<2, 1, false>()
}
#[test]
fn compact() {
    exercise::<3, 1, false>();
    exercise::<8, 1, false>()
}
#[test]
fn dynamic_range() {
    exercise::<8, 1, true>()
}
#[test]
fn wide() {
    exercise::<9, 2, true>()
}
