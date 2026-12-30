#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_stages::{calibrate, Pipeline};
use tt_startup::{write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

#[cfg(feature = "journal")]
mod journal;
#[cfg(feature = "journal")]
use journal::Driver;
#[cfg(not(feature = "journal"))]
struct Driver;
// Deterministic acquisition peer. Responses can arrive after cancellation.
const SAMPLE: u8 = 22;
fn sample(tag: u32) -> u8 {
    u8::try_from(tt_startup::invoke(SAMPLE, tag)).unwrap()
}
fn reading(tag: u32) -> Action {
    Action::Run(
        0,
        match tag {
            1 => 12,
            2 => 78,
            3 => 20,
            _ => 255,
        },
    )
}
#[cfg(not(feature = "journal"))]
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        if t == Trap::Service(SAMPLE) {
            return reading(arg);
        }
        Action::Run(c.current, u32::MAX)
    }
}

const TASKS: usize = 1 + cfg!(feature = "journal") as usize;
impl Config<TASKS> for Driver {
    const RX: bool = false;
    const TIMER: bool = false;
    const STACKS: [usize; TASKS] = [
        2 * DEFAULT,
        #[cfg(feature = "journal")]
        DEFAULT,
    ];
}
type Jobs = Option<u8>;
impl Startup<TASKS> for Driver {
    type State = Self;
    fn boot() -> Self {
        #[cfg(feature = "journal")]
        return Self::Idle;
        #[cfg(not(feature = "journal"))]
        Self
    }
    #[cfg(feature = "journal")]
    const WORKER: Option<tt_startup::Handler> = Some(journal::writer);
    fn main(_: Device) -> ! {
        let mut p = Pipeline::new(Jobs::default(), calibrate);
        let old = p.request().unwrap();
        assert!(p.request().is_none() && p.cancel(old));
        let a = p.request().unwrap();
        assert!(!p.response(old, sample(old)) && !p.response(a, 126) && p.response(a, sample(a)));
        let b = p.request().unwrap();
        let v = sample(b);
        assert!(!p.response(b, v));
        let first = p.prepare().unwrap();
        assert!(p.response(b, v) && p.prepare().is_none());
        write(b"MIX TAG RETRY\n");
        #[cfg(feature = "journal")]
        journal::run(&mut p, first);
        #[cfg(not(feature = "journal"))]
        {
            assert_eq!(p.act(first, |v| Some((v >= 80, v))), Some((true, 80)));
            let second = p.prepare().unwrap();
            assert_eq!(p.act(second, |v| Some((v >= 80, v))), Some((false, 22)));
        }
        write(b"MIX HOT 80 COOL 22\n");
        loop {
            tt_startup::wait()
        }
    }
}
tt_startup::install!(crate::Driver);
