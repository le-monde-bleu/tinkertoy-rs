//! Two incarnations in one fixed machine window. Neither old continuation may resume.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]

use tt_composition::machine::workers::Workers;
use tt_modules::scheduler::{
    assembly::Fifo,
    checked::{Domain, Member},
};
use tt_startup::{
    invoke, write, Action, Config, Context, Device, FrameCommit, Policy, Startup, Trap, DEFAULT,
};

static DOMAIN: Domain = Domain::new();
type Key = Member<'static>;
struct Driver {
    workers: Workers<'static, u32, Fifo<2>, 2, 1>,
    key: Option<Key>,
    previous: Option<Key>,
    window: Option<usize>,
    generation: u32,
}
impl Config<2> for Driver {
    const RX: bool = false;
    const TIMER: bool = false;
    const STACKS: [usize; 2] = [DEFAULT; 2];
    const DEFER_WORKERS: bool = true;
}
impl Startup<2> for Driver {
    type State = Self;
    const WORKER: Option<tt_startup::Handler> = Some(worker);
    fn boot() -> Self {
        Self {
            workers: Workers::new(&DOMAIN),
            key: None,
            previous: None,
            window: None,
            generation: 0,
        }
    }
    fn main(_: Device) -> ! {
        for generation in 1..=2 {
            assert_eq!(invoke(16, 0), 0);
            assert_eq!(invoke(17, 0), generation);
            if generation == 1 {
                assert_eq!(invoke(19, 0), 0);
            }
            assert_eq!(invoke(20, 0), generation);
        }
        write(b"P14 REUSE OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
extern "C" fn worker() -> ! {
    match invoke(18, 0) {
        1 => {
            write(b"P14 SUSPEND\n");
            invoke(21, 0);
        }
        2 => {
            write(b"P14 EXIT\n");
            invoke(19, 0);
        }
        _ => unreachable!(),
    }
    unreachable!()
}
impl Policy for Driver {
    fn committed(&mut self, proof: FrameCommit<'_>) {
        assert!(self.workers.committed(proof))
    }
    fn handle(&mut self, c: Context, t: Trap, _: u32) -> Action {
        let Trap::Service(id) = t else { unreachable!() };
        let w = &mut self.workers;
        match (c.current, id) {
            (0, 16) => {
                self.generation += 1;
                let action = w.reserve(1, self.generation).unwrap();
                assert!(w.publish(1).is_err());
                action
            }
            (0, 17) => {
                let m = w.publish(1).unwrap();
                self.key = Some(m);
                if let Some(old) = self.previous {
                    assert!(w.choose(|_| Some(old)).is_err() && w.reclaim(old).is_none());
                }
                let next = w.choose(|ready| ready.first().copied()).unwrap();
                Action::Run(next.slot(), self.generation)
            }
            (1, 18) => {
                assert!(w.live(self.key.unwrap()));
                assert_eq!(*self.window.get_or_insert(c.window_start), c.window_start);
                Action::Run(1, self.generation)
            }
            (1, 21) => Action::Run(0, 0),
            (0, 19) | (1, 19) => {
                let m = self.key.unwrap();
                let action = w.retire(m, c.current).unwrap();
                assert!(!w.live(m) && w.reclaim(m).is_none() && w.reserve(1, 0).is_err());
                action
            }
            (0, 20) => {
                let m = self.key.take().unwrap();
                let returned = w.reclaim(m).unwrap();
                assert!(w.reclaim(m).is_none());
                self.previous = Some(m);
                Action::Run(0, returned)
            }
            _ => unreachable!(),
        }
    }
}
tt_startup::install!(crate::Driver);
