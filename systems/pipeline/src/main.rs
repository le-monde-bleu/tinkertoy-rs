#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[path = "../../shared/decimal.rs"]
mod decimal;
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
    iot_pipeline::source(|v| {
        invoke(17, v.into());
    });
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
        let sum = iot_pipeline::run(
            &mut pipe,
            |pipe| {
                let k = pipe.request().unwrap();
                assert!(invoke(16, 0) == 0);
                assert!(pipe.response(k, invoke(18, 0) as u8));
            },
            |pipe| {
                let k = pipe.prepare()?;
                Some(pipe.act(k, Some).unwrap())
            },
        );
        write(b"PIPE FIFO ");
        decimal::write(sum);
        write(b"\n");
        loop {
            tt_startup::wait()
        }
    }
}
tt_startup::install!(crate::Driver);
