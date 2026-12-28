//! Central serialized gate with explicit epoch, notification, return and commit.
//! Reconnect is permitted only after storage has come home.
use control::{ClosedSession, Session, Sessions};
#[derive(Default, Clone, Copy)]
struct Gate {
    epoch: u16,
    last: u16,
    live: bool,
    value: Option<u8>,
    stopped: bool,
    home: bool,
    notified: bool,
    cancelled: bool,
}
impl Gate {
    fn reconnect(&mut self) -> Option<()> {
        if self.live {
            return None;
        }
        *self = Self {
            epoch: self.epoch.checked_add(1)?,
            ..Self::default()
        };
        Some(())
    }
    fn event(&mut self, e: u16, n: u16, op: u8, v: u8) -> bool {
        if self.epoch != e || n == 0 {
            return false;
        }
        if op == 1 && !self.live && self.last.checked_add(1) == Some(n) && v == 0 {
            *self = Self {
                epoch: e,
                last: n,
                live: true,
                ..Self::default()
            };
            return true;
        }
        if !self.live || self.last != n || self.home && self.notified {
            return false;
        }
        match op {
            2 if self.value.is_none() && !self.stopped && v <= 125 => self.value = Some(v),
            3 if !self.stopped && (self.value.is_some() || self.cancelled) => self.stopped = true,
            4 if self.stopped && !self.home => self.home = true,
            5 if self.value.is_some() && !self.notified => self.notified = true,
            6 if !self.cancelled => self.cancelled = true,
            _ => return false,
        }
        if self.cancelled && self.home {
            self.live = false
        }
        true
    }
}
impl Session for Gate {
    fn command(&mut self, op: u8, n: u16, v: u8) -> bool {
        self.event(self.epoch, n, op, v)
    }
    fn try_consume<T>(&mut self, n: u16, f: impl FnOnce(u8) -> Option<T>) -> Option<(u8, T)> {
        if !self.live || n != self.last || !self.notified || !self.home || self.cancelled {
            return None;
        }
        let x = self.value?;
        let result = f(x)?;
        self.live = false;
        Some((x, result))
    }
}
#[test]
fn reconnect() {
    let mut q = Gate::default();
    assert!(q.command(1, 1, 0));
    assert!(q.reconnect().is_none());
    for op in [6, 3, 4] {
        assert!(q.command(op, 1, 0))
    }
    q.reconnect().unwrap();
    assert!(q.command(1, 1, 0));
    assert!(!q.event(0, 1, 2, 32));
    assert!(q.event(1, 1, 2, 8));
    assert!(!q.event(0, 1, 5, 0));
}
fn sequence(s: &mut impl Session, n: u16, path: &[u8]) -> Vec<u8> {
    let mut r = vec![];
    for &op in path {
        let v = match op {
            7 | 8 => {
                let mut seen = false;
                let x = s.try_consume(n, |a| {
                    seen = true;
                    (op == 8).then_some(a)
                });
                x.map_or(if seen { 2 } else { 0 }, |(_, b)| b)
            }
            _ => s.command(op, n, if op == 2 { 81 } else { 0 }) as u8,
        };
        r.push(v);
    }
    r
}
#[test]
fn common() {
    for path in [
        &[1, 2, 5, 8, 3, 4, 7, 8, 8][..],
        &[1, 2, 3, 4, 8, 5, 7, 8, 8],
        &[1, 2, 6, 5, 3, 4, 8],
        &[1, 6, 3, 4, 8],
    ] {
        let mut buf = [[0]; 1];
        let mut q = Sessions::new(&mut buf);
        let mut s = ClosedSession::<1>::default();
        let mut g = Gate::default();
        for n in 1..=2 {
            let expected = sequence(&mut g, n, path);
            assert_eq!(sequence(&mut q, n, path), expected);
            assert_eq!(sequence(&mut s, n, path), expected);
        }
    }
    println!(
        "host bytes Q+={} Closed={} Queue+buffer={}",
        std::mem::size_of::<Gate>(),
        std::mem::size_of::<ClosedSession<1>>(),
        std::mem::size_of::<Sessions<1>>() + 1
    );
}
