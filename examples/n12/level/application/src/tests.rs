use super::*;
#[test]
fn permissions() {
    let mut r = Router::<System>::boot();
    for (id, req) in [
        (0, Unknown),
        (0, Service(4)),
        (0, Service(99)),
        (0, Service(17)),
        (1, Service(17)),
        (usize::MAX, Receive),
    ] {
        assert_eq!(r.dispatch(id, req, 0), (id, DENIED));
    }
    assert_eq!(r.dispatch(0, Service(READ), DENIED), (0, DENIED));
    assert_eq!(r.dispatch(0, Service(READ), 0), (0, 0));
}
#[test]
fn roundtrip() {
    let mut r = Router::<System>::boot();
    for i in [255u32, 0, 1] {
        let v = (1 << 24) | (i << 8) | 29;
        assert_eq!(r.dispatch(0, Receive, 0), (0, 0));
        #[cfg(feature = "threads")]
        {
            let late = cfg!(any(feature = "coop", feature = "clock"));
            assert_eq!(r.dispatch(0, Service(SUBMIT), v), ((!late) as usize, v));
            assert_eq!(r.dispatch(0, Service(SUBMIT), v), (0, DENIED));
            #[cfg(feature = "coop")]
            assert_eq!(r.dispatch(0, Service(YIELD), 0), (1, 0));
            #[cfg(feature = "clock")]
            assert_eq!(r.dispatch(0, Tick, 0), (1, 0));
            assert_eq!(r.dispatch(1, Service(TAKE), 0), (1, v));
            assert_eq!(r.dispatch(1, Service(READ), 0), (1, DENIED));
        }
        assert_eq!(r.dispatch(THREADS as usize, Service(ACK), v), (0, v));
        assert_eq!(r.dispatch(1, Service(ACK), v), (1, DENIED));
        let counter = if cfg!(feature = "stats") {
            (i as u8).wrapping_add(2) as u32
        } else {
            0
        };
        assert_eq!(r.dispatch(0, Service(READ), 0), (0, v | (counter << 16)));
        assert_eq!(r.dispatch(0, Service(READ), 0), (0, 0));
    }
}
struct Redirect(usize);
impl Mapper<Context> for Redirect {
    type Next = usize;
    fn route(&mut self, _: Request, c: &mut Context) -> usize {
        assert_eq!(c.argument(1), None);
        self.0 = c.argument(0).unwrap() as usize;
        c.reply(7);
        c.caller()
    }
}
struct Hook;
impl Injector<Redirect, usize> for Hook {
    fn inject(&mut self, m: &mut Redirect, _: usize, n: &mut usize) {
        *n = m.0
    }
}
impl tt_dispatch::System for Redirect {
    type Map = Self;
    type Hook = Hook;
    const WORKER: Option<fn(&mut dyn Services) -> !> = Some(|_| panic!());
    const TABLE: &'static [Bind] = &[
        Bind(Service(16), 1, WakePeer),
        Bind(Service(17), 3, Local),
        Bind(Service(18), 3, Choose),
        Bind(Service(19), 3, Park),
    ];
    fn init() -> (Self, Hook) {
        (Self(0), Hook)
    }
    fn start(_: &mut impl Input) -> ! {
        panic!()
    }
}
#[test]
fn post_hook_gate() {
    let mut r = Router::<Redirect>::boot();
    assert_eq!(r.dispatch(0, Service(19), 1), (0, DENIED));
    assert_eq!(r.dispatch(0, Service(16), 2), (0, DENIED));
    assert_eq!(r.dispatch(0, Service(18), 1), (0, DENIED));
    assert_eq!(r.dispatch(0, Service(16), 1), (1, 7));
    assert_eq!(r.dispatch(1, Service(17), 0), (1, DENIED));
    assert_eq!(r.dispatch(1, Service(19), 1), (1, DENIED));
    assert_eq!(r.dispatch(1, Service(19), 0), (0, 7));
    assert_eq!(r.dispatch(1, Service(17), 1), (1, DENIED));
}
