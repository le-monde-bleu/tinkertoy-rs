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
type ReadyQueue = Fifo<2>;
fn select<'a>(ready: &[Member<'a>]) -> Option<Member<'a>> {
    ready.first().copied()
}
struct Driver {
    workers: Workers<'static, u32, ReadyQueue, 2, 1>,
    key: Option<Member<'static>>,
    value: u32,
}
impl Config<2> for Driver {
    const STACKS: [usize; 2] = [DEFAULT; 2];
    const RX: bool = false;
    const TIMER: bool = false;
    const DEFER_WORKERS: bool = true;
}
impl Policy for Driver {
    fn committed(&mut self, p: FrameCommit<'_>) {
        assert!(self.workers.committed(p))
    }
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        let w = &mut self.workers;
        match (c.current, t) {
            (0, Trap::Service(16)) => w.reserve(1, arg).unwrap(),
            (0, Trap::Service(17)) => {
                let k = w.publish(1).unwrap();
                if let Some(old) = self.key {
                    assert!(w.choose(|_| Some(old)).is_err())
                }
                self.key = Some(k);
                let chosen = w.choose(select).unwrap();
                Action::Run(chosen.slot(), 0)
            }
            (1, Trap::Service(18)) => Action::Run(1, self.value),
            (1, Trap::Service(19)) => {
                let k = self.key.unwrap();
                let a = w.retire(k, 1).unwrap();
                assert!(w.reclaim(k).is_none());
                self.value = arg;
                a
            }
            (0, Trap::Service(20)) => {
                let k = self.key.unwrap();
                assert_eq!(w.reclaim(k), Some(self.value));
                assert!(w.reclaim(k).is_none());
                Action::Run(0, self.value)
            }
            _ => Action::Run(c.current, u32::MAX),
        }
    }
}
extern "C" fn worker() -> ! {
    let v = iot_lifecycle::worker(invoke(18, 0) as u8);
    invoke(19, v.into());
    unreachable!()
}
impl Startup<2> for Driver {
    type State = Self;
    const WORKER: Option<tt_startup::Handler> = Some(worker);
    fn boot() -> Self {
        Self {
            workers: Workers::new(&DOMAIN),
            key: None,
            value: 0,
        }
    }
    fn main(_: Device) -> ! {
        for i in 1..=u32::from(iot_lifecycle::CYCLES) {
            assert_eq!(invoke(16, i), 0);
            assert_eq!(invoke(17, 0), 0);
            assert_eq!(invoke(20, 0), i);
        }
        write(b"LIFE 6 RECLAIMED\n");
        loop {
            tt_startup::wait()
        }
    }
}
tt_startup::install!(crate::Driver);
