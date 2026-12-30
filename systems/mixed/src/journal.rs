use super::*;
use tt_modules::services::full::{Auto, Bound, Direct, Loan, Select};
use tt_startup::invoke;

type Port = Direct;
type Mode = Auto;
type Log = Bound<Port, Mode, 1, 1>;
static JOURNAL: Log = Log::new();
const BEGIN: u8 = 16;
const VALUE: u8 = 17;
const TAG: u8 = 18;
const SEALED: u8 = 19;
const STOP: u8 = 20;
const DONE: u8 = 21;

pub enum Driver {
    Idle,
    Loaded(u8),
    Writing(u8, u32),
    Sealed(u32),
    Returning(u32),
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        use Driver::*;
        match (c.current, t, &*self) {
            (0, Trap::Service(SAMPLE), _) => reading(arg),
            (0, Trap::Service(VALUE), Idle) if arg <= 125 => {
                *self = Loaded(arg as u8);
                Action::Run(0, 0)
            }
            (0, Trap::Service(BEGIN), Loaded(v)) => {
                *self = Writing(*v, arg);
                Action::Run(1, 0)
            }
            (0, Trap::Service(TAG), Sealed(k)) => Action::Run(0, *k),
            (1, Trap::Service(TAG), Writing(_, k)) => Action::Run(1, *k),
            (1, Trap::Service(VALUE), Writing(v, _)) => Action::Run(1, *v as u32),
            (1, Trap::Service(SEALED), Writing(_, k)) if arg == *k => {
                *self = Sealed(arg);
                Action::Run(0, arg)
            }
            (0, Trap::Service(STOP), Sealed(k)) if arg == *k => {
                *self = Returning(arg);
                Action::Run(1, arg)
            }
            (1, Trap::Service(DONE), Returning(k)) if arg == *k => {
                *self = Idle;
                Action::Run(0, 0)
            }
            _ => Action::Run(c.current, u32::MAX),
        }
    }
}

pub extern "C" fn writer() -> ! {
    loop {
        let tag = invoke(TAG, 0);
        let v = u8::try_from(invoke(VALUE, 0)).unwrap();
        fill(JOURNAL.lend(0, tag).unwrap(), v, tag);
        assert_eq!(invoke(DONE, tag), 0);
    }
}
// Only this transfer of a unique loan crosses the replaceable writer boundary.
fn fill(mut loan: Loan<'_, 1, <Mode as Select<Port>>::Flag>, v: u8, tag: u32) {
    assert!(loan.push(v));
    let frame = loan.finish().ok().unwrap();
    assert_eq!(invoke(SEALED, tag), tag);
    Port::release(frame);
}

pub fn run(p: &mut Pipeline<Jobs, impl FnMut(&mut u8) -> u8>, first: u32) {
    let mut owner = JOURNAL.owner().unwrap();
    let mut key = first;
    for (hot, value) in [(true, 80), (false, 22)] {
        let (alarm, (r, v)) = p.act(key, |v| Some((owner.issue(0, 0).ok()?, v))).unwrap();
        assert_eq!((alarm, v), (hot, value));
        assert!(p.act(key, Some).is_none());
        let tag = r.sequence();
        assert_eq!(invoke(VALUE, v.into()), 0);
        // Run replies to the suspended caller, not the next task.
        assert_eq!(invoke(BEGIN, tag), 0);
        assert!(owner.complete(r, invoke(TAG, 0)));
        assert!(!owner.confirm_stopped(r));
        if hot {
            key = p.prepare().unwrap();
            assert!(p.act(key, |_| owner.issue(0, 0).ok()).is_none());
        }
        assert_eq!(invoke(STOP, tag), tag);
        assert!(owner.confirm_stopped(r) && owner.notify(r));
        let d = owner.claim(r, 0).unwrap();
        assert_eq!(owner.commit(d, |bytes| bytes == &[v]).ok(), Some(true));
        assert!(owner.ack(r, 0));
    }
    write(b"MIX LOG 2 ACK\n");
}
