//! Direct CPU return. Only the wiring has access to the physical channel.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
#[path = "../../shared/decimal.rs"]
mod decimal;
use tt_modules::services::full::{Auto, Bound, Direct};
use tt_startup::{invoke, write, Config, Device, Startup, DEFAULT};

type Port = Direct;
type Mode = Auto;
type Pipe = Bound<Port, Mode, 2, 2>;
static PIPE: Pipe = Pipe::new();
const RUN: u8 = 16;
const TAG: u8 = 17;
const PAUSE: u8 = 18;
const CLIENT: u8 = 0;
const REQUEST_STOP: u8 = 19;
const REPLY: u8 = 20;
const STOP_TAG: u8 = 21;
mod session;
struct Driver;
impl Config<2> for Driver {
    const RX: bool = false;
    const TIMER: bool = false;
    const STACKS: [usize; 2] = [2 * DEFAULT, DEFAULT];
}
fn pause() {
    assert!(invoke(PAUSE, u32::MAX) == 0)
}
extern "C" fn sensor() -> ! {
    #[cfg(feature = "acceptance")]
    assert!(invoke(RUN, 0) == u32::MAX);
    let first = invoke(TAG, 0);
    let mut a = PIPE.lend(0, first).unwrap();
    assert!(a.push(0x55));
    pause(); // writer still live when the owner times out
    assert!(invoke(STOP_TAG, 0) == first);
    a.abort(); // return a partial frame without publishing it
    pause();

    let second = invoke(TAG, 0);
    let mut b = PIPE.lend(0, second).unwrap();
    demo_sampler::sample(4095, |byte| assert!(b.push(byte)));
    let done = b.finish().ok().unwrap();
    assert!(invoke(PAUSE, second) == 0); // completion includes the writer's response tag
    assert!(invoke(STOP_TAG, 0) == second);
    Port::release(done);
    loop {
        pause()
    }
}
impl Startup<2> for Driver {
    const WORKER: Option<tt_startup::Handler> = Some(sensor);
    type State = session::Session;
    fn boot() -> Self::State {
        Self::State::default()
    }
    fn main(_: Device) -> ! {
        let mut owner = PIPE.owner().unwrap();
        let a = owner.issue(0, CLIENT).unwrap();
        #[cfg(feature = "acceptance")]
        assert!(invoke(TAG, 0) == u32::MAX);
        assert!(invoke(RUN, a.sequence()) == 0);
        assert!(owner.cancel(a, CLIENT));
        #[cfg(feature = "acceptance")]
        assert!(owner.issue(0, CLIENT).err() == Some(tt_modules::services::pool::Error::Busy));
        #[cfg(feature = "acceptance")]
        assert!(!owner.confirm_stopped(a));
        assert!(invoke(REQUEST_STOP, a.sequence()) == 0);
        assert!(owner.confirm_stopped(a));
        write(b"P15 TIMEOUT STOP\n");

        let b = owner.issue(0, CLIENT).unwrap();
        assert!(invoke(RUN, b.sequence()) == 0);
        #[cfg(feature = "acceptance")]
        assert!(!owner.complete(a, a.sequence()) && !owner.complete(b, a.sequence()));
        #[cfg(feature = "acceptance")]
        assert!(owner.notice().is_none() && PIPE.lend(0, b.sequence()).is_none());
        assert!(owner.complete(b, invoke(REPLY, 0)));
        #[cfg(feature = "acceptance")]
        assert!(!owner.cancel(b, CLIENT));
        #[cfg(feature = "acceptance")]
        assert!(invoke(REQUEST_STOP, a.sequence()) == u32::MAX);
        #[cfg(feature = "acceptance")]
        assert!(!owner.confirm_stopped(b));
        assert!(invoke(REQUEST_STOP, b.sequence()) == 0);
        assert!(owner.confirm_stopped(b));

        // A second real sample occupies the sole notice and then the consumer.
        let c = owner.issue(1, CLIENT).unwrap();
        let mut w = PIPE.lend(1, c.sequence()).unwrap();
        demo_sampler::sample(0, |v| assert!(w.push(v)));
        Port::release(w.finish().ok().unwrap());
        assert!(owner.complete(c, c.sequence()) && owner.confirm_stopped(c));
        assert!(owner.notify(c) && !owner.notify(b));
        let mut app = demo_sampler::App::default();
        let d = owner.claim(c, CLIENT).unwrap();
        assert!(owner.commit(d, |v| app.accept(v)).ok() == Some(true));
        assert!(owner.ack(c, CLIENT));
        assert!(owner.notify(b));
        #[cfg(feature = "acceptance")]
        assert!(!owner.notify(b));
        let mv = app.retry(
            |app| {
                let d = owner.claim(b, CLIENT).unwrap();
                let ok = owner.commit(d, |v| app.accept(v)).ok().unwrap();
                if ok {
                    assert!(owner.ack_pending(b));
                    #[cfg(feature = "acceptance")]
                    assert!(owner.claim(b, CLIENT).is_none());
                    assert!(owner.ack(b, CLIENT));
                    #[cfg(feature = "acceptance")]
                    assert!(!owner.ack(b, CLIENT));
                }
                ok
            },
            |msg| write(msg),
        );
        write(b"P15 B ");
        decimal::write(mv.into());
        write(b" ONCE\n");
        loop {
            tt_startup::wait()
        }
    }
}
tt_startup::install!(crate::Driver);
