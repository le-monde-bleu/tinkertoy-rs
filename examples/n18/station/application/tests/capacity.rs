#![forbid(unsafe_code)]
use tt_dispatch::{Action::*, Callers::*, Request::*, *};
const N: usize = 257;
const B: usize = bytes(N);
struct Graph;
struct Policy;
struct Hook;
fn unused(_: &mut dyn Services) -> ! {
    unreachable!()
}
impl System for Graph {
    const TASKS: &'static [Task] = &{
        let mut t = [Task {
            entry: Some(unused),
            priority: 0,
            ready: false,
            stack: 512,
        }; N];
        t[0].entry = None;
        t[0].ready = true;
        t[256].ready = true;
        t
    };
    type Map = Policy;
    type Hook = Hook;
    const TIMER: bool = true;
    const TABLE: &'static [Binding] = &[
        Binding::new(Tick, All, Choose),
        Binding(Service(16), 1, WakeIn(1, N)),
        Binding::new(Service(17), All, Park),
        Binding::new(Service(18), Tasks(&[8, 64, 256]), Local),
        Binding(Service(19), 1, Local),
        Binding::new(Service(20), Tasks(&[256]), Wake(0)),
    ];
    fn init() -> (Policy, Hook) {
        (Policy, Hook)
    }
    fn start(_: &mut impl Input) -> ! {
        unreachable!()
    }
}
impl Mapper<Context<B>> for Policy {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context<B>) -> usize {
        assert!(!c.is_ready(N) && !c.is_ready(usize::MAX));
        assert!(c.peer().is_none());
        let next = c.argument(0).unwrap() as usize;
        if r == Service(16) {
            assert!(c.is_ready(next));
        }
        if r == Service(17) {
            assert!(!c.is_ready(c.caller()));
        }
        if next == 43 {
            c.reply(DENIED)
        }
        next
    }
}
impl Injector<Policy, usize> for Hook {
    fn inject(&mut self, _: &mut Policy, _: usize, id: &mut usize) {
        if *id == 42 {
            *id = usize::MAX;
        }
    }
}
type R = Router<Graph, B>;
#[test]
fn capacity_and_high_initial_bit() {
    assert_eq!(
        [1, 8, 9, 16, 17, 64, 65, 256, 257].map(bytes),
        [1, 1, 2, 2, 3, 8, 9, 32, 33]
    );
    let mut r = R::boot();
    assert_eq!(r.dispatch(0, Tick, 256), (256, 0));
    assert_eq!(r.dispatch(256, Service(19), 256), (256, DENIED));
    assert_eq!(r.dispatch(256, Service(18), 256), (256, 0));
    for id in [N, usize::MAX] {
        assert_eq!(r.dispatch(id, Tick, 0), (id, DENIED));
    }
}
#[test]
fn high_caller_can_restore_zero_but_cannot_empty_the_set() {
    let mut r = R::boot();
    assert_eq!(r.dispatch(0, Service(17), 256), (256, 0));
    assert_eq!(r.dispatch(256, Service(17), 0), (256, DENIED));
    assert_eq!(r.dispatch(256, Service(20), 0), (0, 0));
    assert_eq!(r.dispatch(0, Service(17), 256), (256, 0));
}
#[test]
fn veto_and_bad_range_commit_nothing() {
    let mut r = R::boot();
    for id in [0, 42, 43, 256, 257, u32::MAX] {
        assert_eq!(r.dispatch(0, Service(16), id), (0, DENIED));
    }
    for id in [42, 43] {
        assert_eq!(r.dispatch(id, Tick, 0), (id, DENIED));
    }
    assert_eq!(r.dispatch(256, Service(17), 42), (256, DENIED));
    assert_eq!(r.dispatch(256, Tick, 0), (0, 0));
}
#[test]
fn byte_boundaries_match_independent_set() {
    let mut r = R::boot();
    let mut set = std::collections::BTreeSet::from([0, 256]);
    for id in [7, 8, 9, 15, 16, 31, 32, 63, 64, 65, 127, 128, 255, 256] {
        let expected = if set.insert(id) { (id, 0) } else { (0, DENIED) };
        assert_eq!(r.dispatch(0, Service(16), id as u32), expected);
        let allowed = [8, 64, 256].contains(&id);
        assert_eq!(
            r.dispatch(id, Service(18), id as u32),
            (id, if allowed { 0 } else { DENIED })
        );
    }
    for i in 0..=N {
        assert_eq!(
            r.dispatch(i, Tick, 0),
            if set.contains(&i) {
                (0, 0)
            } else {
                (i, DENIED)
            }
        );
    }
    for i in set.into_iter().skip(1) {
        assert_eq!(r.dispatch(i, Service(17), 0), (0, 0));
        assert_eq!(r.dispatch(i, Tick, 0), (i, DENIED));
    }
}
