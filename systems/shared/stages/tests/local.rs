#![forbid(unsafe_code)]
use tt_modules::services::{
    full::{Auto, Bound, Direct, Split},
    local::ClosedSession,
};
use tt_stages::{calibrate, Jobs, Pipeline};

#[derive(Default)]
struct Mailbox {
    used: bool,
    value: u8,
}
impl Jobs for Mailbox {
    fn push(&mut self, value: u8) -> bool {
        if self.used {
            return false;
        }
        self.used = true;
        self.value = value;
        true
    }
    fn pop(&mut self) -> Option<u8> {
        core::mem::take(&mut self.used).then_some(self.value)
    }
}
#[test]
fn replace_one_binding() {
    fn run(j: impl Jobs, s: impl FnMut(&mut u8) -> u8) {
        let mut p = Pipeline::new(j, s);
        let old = p.request().unwrap();
        assert!(p.request().is_none() && p.cancel(old));
        let a = p.request().unwrap();
        assert!(!p.response(old, 5) && !p.response(a, 126));
        assert!(p.response(a, 78) && !p.cancel(a));
        let b = p.request().unwrap();
        assert!(!p.response(b, 123));
        let key = p.prepare().unwrap();
        assert!(p.response(b, 123) && p.prepare().is_none());
        assert!(p.act(key + 1, |_| -> Option<()> { panic!() }).is_none());
        assert!(p.act(key, |_| None::<()>).is_none());
        assert_eq!(p.act(key, |v| Some((v >= 80, v))), Some((true, 80)));
        assert!(p.act(key, Some).is_none());
        let next = p.prepare().unwrap();
        assert_eq!(p.act(next, |v| Some((v >= 80, v))), Some((true, 125)));
    }
    run(None, calibrate);
    run(Mailbox::default(), calibrate);
    run(None, |v| (*v + 2).min(125));
}

#[test]
fn closed_retry_no_overwrite() {
    let mut c = ClosedSession::default();
    let a = c.begin(41).unwrap();
    assert_eq!(c.begin(42), Err(42));
    assert_eq!(c.try_commit(a, |_| None::<u8>), None);
    assert_eq!(c.try_commit(a, |v| Some(*v)), Some(41));
    let b = c.begin(42).unwrap();
    assert!(c.try_commit(a, |_| Some(())).is_none());
    assert_eq!(c.try_commit(b, |v| Some(*v)), Some(42));
}

#[test]
fn only_change_journal() {
    macro_rules! exercise {
        ($port:ty) => {{
            let channel = Bound::<$port, Auto, 1, 1>::new();
            let mut owner = channel.owner().unwrap();
            let mut p = Pipeline::new(None, calibrate);
            let a = p.request().unwrap();
            assert!(p.response(a, 78));
            let key = p.prepare().unwrap();
            let (r, v) = p.act(key, |v| Some((owner.issue(0, 0).ok()?, v))).unwrap();
            assert!(v >= 80);
            let mut w = channel.lend(0, r.sequence()).unwrap();
            assert!(w.push(v));
            let done = w.finish().ok().unwrap();
            assert!(owner.complete(r, r.sequence()) && !owner.confirm_stopped(r));
            <$port>::release(done);
            assert!(owner.confirm_stopped(r) && owner.notify(r));
            let d = owner.claim(r, 0).unwrap();
            assert_eq!(owner.commit(d, |frame| frame == &[80]).ok(), Some(true));
            assert!(owner.ack(r, 0) && !owner.ack(r, 0));
        }};
    }
    exercise!(Direct);
    exercise!(Split);
}
