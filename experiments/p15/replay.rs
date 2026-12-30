//! The event array is extracted from the frozen P11 strong controls by check.py.
#![forbid(unsafe_code)]
use tt_modules::services::full::{Channel, Full as Owner, Phase};
#[derive(Debug)]
enum Event {
    Issue,
    Cancel,
    Complete,
    Stop,
    Full,
    Notify,
    Claim,
    Fail,
    Commit,
    Ack,
}
use Event::*;
fn main() {
    let ch = Channel::<2, 1>::new();
    let mut f = Owner::<2, 1, 2>::attach(&ch).unwrap();
    let mut keys = [None; 3];
    let mut writer = None;
    let mut ready = None;
    let mut delivery = None;
    let mut commits = 0;
    for (op, i, ok) in include!("events.rs") {
        let k = keys[i];
        let result = match op {
            Issue => f.issue(0, 0).is_ok_and(|r| {
                keys[i] = Some(r);
                writer = ch.lend(0, r.sequence());
                assert!(writer.as_mut().unwrap().push(10 * i as u8));
                true
            }),
            Cancel => f.cancel(k.unwrap(), 0),
            Complete => {
                if i == 2 {
                    ready = Some(writer.take().unwrap().finish().ok().unwrap())
                }
                let r = k.unwrap();
                f.complete(r, r.sequence())
            }
            Stop => {
                if i == 1 {
                    writer.take().unwrap().abort()
                } else {
                    ready.take().unwrap().give()
                }
                f.confirm_stopped(k.unwrap())
            }
            Full => {
                let other = f.issue(1, 1).unwrap();
                let mut w = ch.lend(1, other.sequence()).unwrap();
                assert!(w.push(99));
                w.finish().ok().unwrap().give();
                assert!(
                    f.complete(other, other.sequence())
                        && f.confirm_stopped(other)
                        && f.notify(other)
                );
                let accepted = f.notify(k.unwrap());
                let d = f.claim(other, 1).unwrap();
                assert_eq!(f.commit(d, |b| b == &[99]).ok(), Some(true));
                assert!(f.ack(other, 1));
                accepted
            }
            Notify => f.notify(k.unwrap()),
            Claim => {
                delivery = f.claim(k.unwrap(), 0);
                delivery.is_some()
            }
            Fail | Commit => {
                let success = matches!(op, Commit);
                delivery.take().is_some_and(|d| {
                    let result = f.commit(d, |b| {
                        assert_eq!(b, &[20]);
                        if success {
                            commits += 1;
                        }
                        success
                    });
                    result.ok() == Some(success)
                })
            }
            Ack => f.ack(k.unwrap(), 0),
        };
        assert_eq!(result, ok);
        println!(
            "{op:?} {i}: {result}, {:?}, commits={commits}",
            f.phase(0).unwrap()
        );
    }
    assert_eq!(commits, 1);
    assert_eq!(f.phase(0), Some(Phase::Free));
    assert!(
        f.notice().is_none()
            && matches!(
                f.issue(0, 0),
                Err(tt_modules::services::pool::Error::Exhausted)
            )
    );
}
