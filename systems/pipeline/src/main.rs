#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_stages::Pipeline;
type Jobs = transfer::Fifo;
use tt_startup::{invoke, write, Config, Device, Startup, DEFAULT};
mod transfer;
struct Driver;
impl Config<2> for Driver {
    const STACKS: [usize; 2] = [DEFAULT; 2];
    const RX: bool = false;
    const TIMER: bool = false;
}
extern "C" fn source() -> ! {
    for v in iot_pipeline::SAMPLES {
        invoke(17, v.into());
    }
    unreachable!()
}
impl Startup<2> for Driver {
    type State = transfer::Transfer;
    const WORKER: Option<tt_startup::Handler> = Some(source);
    fn boot() -> Self::State {
        Self::State::default()
    }
    fn main(_: Device) -> ! {
        let mut pipe = Pipeline::new(Jobs::default(), iot_pipeline::stage);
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
