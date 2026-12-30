//! Direct CPU return. Only the wiring has access to the physical channel.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_modules::services::{
    full::{Auto, Bound, Direct},
    pool::Error,
};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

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
enum Driver {
    Idle,
    Active(u32),
    Responded(u32),
    Stopping(u32),
}
impl Config<2> for Driver {
    const RX: bool = false;
    const TIMER: bool = false;
    const STACKS: [usize; 2] = [2 * DEFAULT, DEFAULT];
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        match (c.current, t) {
            (0, Trap::Service(RUN)) if matches!(self, Self::Idle) => {
                *self = Self::Active(arg);
                Action::Run(1, 0)
            }
            (0, Trap::Service(REQUEST_STOP)) if matches!(self,Self::Active(tag)|Self::Responded(tag) if *tag==arg) =>
            {
                *self = Self::Stopping(arg);
                Action::Run(1, 0)
            }
            (0, Trap::Service(REPLY)) => match *self {
                Self::Responded(tag) => Action::Run(0, tag),
                _ => Action::Run(0, u32::MAX),
            },
            (1, Trap::Service(TAG)) => match *self {
                Self::Active(tag) => Action::Run(c.current, tag),
                _ => Action::Run(c.current, u32::MAX),
            },
            (1, Trap::Service(STOP_TAG)) => match *self {
                Self::Stopping(tag) => Action::Run(1, tag),
                _ => Action::Run(1, u32::MAX),
            },
            (1, Trap::Service(PAUSE)) => {
                if matches!(self, Self::Stopping(_)) {
                    *self = Self::Idle
                } else if matches!(self,Self::Active(tag) if *tag==arg) {
                    *self = Self::Responded(arg)
                }
                Action::Run(0, 0)
            }
            _ => Action::Run(c.current, u32::MAX),
        }
    }
}
fn pause() {
    assert_eq!(invoke(PAUSE, u32::MAX), 0)
}
extern "C" fn sensor() -> ! {
    assert_eq!(invoke(RUN, 0), u32::MAX);
    let first = invoke(TAG, 0);
    let mut a = PIPE.lend(0, first).unwrap();
    assert!(a.push(0x55));
    pause(); // writer still live when the owner times out
    assert_eq!(invoke(STOP_TAG, 0), first);
    a.abort(); // return a partial frame without publishing it
    pause();

    let second = invoke(TAG, 0);
    let mut b = PIPE.lend(0, second).unwrap();
    demo_sampler::sample(4095, |byte| assert!(b.push(byte)));
    let done = b.finish().ok().unwrap();
    assert_eq!(invoke(PAUSE, second), 0); // completion includes the writer's response tag
    assert_eq!(invoke(STOP_TAG, 0), second);
    Port::release(done);
    loop {
        pause()
    }
}
impl Startup<2> for Driver {
    const WORKER: Option<tt_startup::Handler> = Some(sensor);
    type State = Self;
    fn boot() -> Self {
        Self::Idle
    }
    fn main(_: Device) -> ! {
        let mut owner = PIPE.owner().unwrap();
        let mut app = demo_sampler::App::default();
        let a = owner.issue(0, CLIENT).unwrap();
        assert_eq!(invoke(TAG, 0), u32::MAX);
        assert_eq!(invoke(RUN, a.sequence()), 0);
        assert!(owner.cancel(a, CLIENT));
        assert_eq!(owner.issue(0, CLIENT).err(), Some(Error::Busy));
        assert!(!owner.confirm_stopped(a));
        assert_eq!(invoke(REQUEST_STOP, a.sequence()), 0);
        assert!(owner.confirm_stopped(a));
        write(b"P15 TIMEOUT STOP\n");

        let b = owner.issue(0, CLIENT).unwrap();
        assert_eq!(invoke(RUN, b.sequence()), 0);
        assert!(!owner.complete(a, a.sequence()) && !owner.complete(b, a.sequence()));
        assert!(owner.notice().is_none() && PIPE.lend(0, b.sequence()).is_none());
        assert!(owner.complete(b, invoke(REPLY, 0)) && !owner.cancel(b, CLIENT));
        assert_eq!(invoke(REQUEST_STOP, a.sequence()), u32::MAX);
        assert!(!owner.confirm_stopped(b));
        assert_eq!(invoke(REQUEST_STOP, b.sequence()), 0);
        assert!(owner.confirm_stopped(b));

        // A second real sample occupies the sole notice and then the consumer.
        let c = owner.issue(1, CLIENT).unwrap();
        let mut w = PIPE.lend(1, c.sequence()).unwrap();
        demo_sampler::sample(0, |v| assert!(w.push(v)));
        Port::release(w.finish().ok().unwrap());
        assert!(owner.complete(c, c.sequence()) && owner.confirm_stopped(c));
        assert!(owner.notify(c) && !owner.notify(b));
        let d = owner.claim(c, CLIENT).unwrap();
        assert!(owner.commit(d, |v| app.accept(v)).ok() == Some(true));
        assert!(owner.ack(c, CLIENT));
        assert!(owner.notify(b) && !owner.notify(b));
        let d = owner.claim(b, CLIENT).unwrap();
        assert!(owner.commit(d, |v| app.accept(v)).ok() == Some(false));
        assert_eq!(app.take(), Some(0));
        write(b"P15 FULL RETRY\n");
        let d = owner.claim(b, CLIENT).unwrap();
        assert!(owner.commit(d, |v| app.accept(v)).ok() == Some(true));
        assert!(owner.ack_pending(b) && owner.claim(b, CLIENT).is_none());
        assert!(owner.ack(b, CLIENT) && !owner.ack(b, CLIENT));
        assert_eq!(app.take(), Some(3300));
        assert_eq!(app.take(), None);
        write(b"P15 B 3300 ONCE\n");
        loop {
            tt_startup::wait()
        }
    }
}
tt_startup::install!(crate::Driver);
