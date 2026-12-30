#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_mixed::{Jobs, Pipeline};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};
struct Fifo([Option<u8>; 2]);
impl Jobs for Fifo {
    fn push(&mut self, v: u8) -> bool {
        let Some(slot) = self.0.iter_mut().find(|v| v.is_none()) else {
            return false;
        };
        *slot = Some(v);
        true
    }
    fn pop(&mut self) -> Option<u8> {
        let first = self.0[0].take();
        self.0[0] = self.0[1].take();
        first
    }
}
struct Driver(u8);
impl Config<2> for Driver {
    const STACKS: [usize; 2] = [DEFAULT; 2];
    const RX: bool = false;
    const TIMER: bool = false;
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        match (c.current, t) {
            (0, Trap::Service(16)) => Action::Run(1, 0),
            (1, Trap::Service(17)) if arg <= 125 => {
                self.0 = arg as u8;
                Action::Run(0, 0)
            }
            (0, Trap::Service(18)) => Action::Run(0, self.0.into()),
            _ => Action::Run(c.current, u32::MAX),
        }
    }
}
extern "C" fn source() -> ! {
    for v in iot_pipeline::SAMPLES {
        invoke(17, v.into());
    }
    unreachable!()
}
impl Startup<2> for Driver {
    type State = Self;
    const WORKER: Option<tt_startup::Handler> = Some(source);
    fn boot() -> Self {
        Self(0)
    }
    fn main(_: Device) -> ! {
        let mut pipe = Pipeline::new(Fifo([None; 2]), iot_pipeline::stage);
        for _ in 0..2 {
            let k = pipe.request().unwrap();
            assert_eq!(invoke(16, 0), 0);
            assert!(pipe.response(k, invoke(18, 0) as u8));
        }
        let mut sum = 0;
        for expected in iot_pipeline::SAMPLES {
            let k = pipe.prepare().unwrap();
            let (_, v) = pipe.act(k, Some).unwrap();
            assert_eq!(v, expected);
            sum += v;
        }
        assert!(pipe.prepare().is_none() && sum == 42);
        write(b"PIPE FIFO 42\n");
        loop {
            tt_startup::wait()
        }
    }
}
tt_startup::install!(crate::Driver);
