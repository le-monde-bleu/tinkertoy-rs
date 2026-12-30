#![forbid(unsafe_code)]
use tt_modules::scheduler::{
    assembly::Fifo,
    checked::{Checked, Domain, Reject},
    Fits, Ready,
};
use tt_modules::services::pool::{Error, Pool};

#[test]
fn completion_is_private_until_publish() {
    let p = Pool::<(), 1, 2>::new();
    let mut rx = p.attach(0).unwrap();
    let t = rx.request().unwrap();
    let mut w = p.grant(0, t.sequence()).unwrap();
    assert!(w.push(4));
    let mut w = w.finish().err().unwrap();
    assert!(w.push(5));
    let done = w.finish().ok().unwrap();
    assert!(rx.take(t).is_none() && p.grant(0, t.sequence()).is_none());
    done.publish();
    assert_eq!(rx.take(t), Some([4, 5]));
    let t = rx.request().unwrap();
    {
        let mut w = p.grant(0, t.sequence()).unwrap();
        assert!(w.push(6) && w.push(7));
        let _lost = w.finish().ok().unwrap();
    }
    assert!(rx.take(t).is_none());
    assert_eq!(rx.request().err(), Some(Error::Busy));
}

// Independent packed FIFO. 1 ignores removals, 2 drops the second admission,
// 3 loses the tail on a non-head removal, 4 fails only on rotation.
#[derive(Default, Clone, Copy)]
struct Flat<const FAULT: usize> {
    a: [usize; 3],
    len: usize,
    removed: bool,
}
impl<const F: usize> Fits<3, 1> for Flat<F> {}
impl<const F: usize> Ready for Flat<F> {
    fn top(&self) -> Option<(usize, usize)> {
        (self.len > 0).then_some((0, self.a[0]))
    }
    fn push(&mut self, _: usize, id: usize, _: fn(usize, usize, usize) -> bool) {
        if (F == 2 && self.len == 1) || (F == 4 && self.removed) {
            return;
        }
        self.a[self.len] = id;
        self.len += 1;
    }
    fn remove(&mut self, _: usize, id: usize) {
        if F == 1 {
            return;
        }
        let i = self.a[..self.len].iter().position(|a| *a == id).unwrap();
        self.a.copy_within(i + 1..self.len, i);
        self.len -= 1;
        if F == 3 && i > 0 {
            self.len = 0
        }
        self.removed = true;
    }
}
fn normal<Q: Fits<3, 1> + Default + Copy>() {
    let d = Domain::new();
    let other = Domain::new();
    let mut q = Checked::<Q, 3, 2>::new(&d);
    let foreign = Checked::<Q, 3, 2>::new(&other).admit(0).unwrap();
    let a = q.admit(0).unwrap();
    let b = q.admit(1).unwrap();
    assert_eq!(q.admit(0).err(), Some(Reject::Invalid));
    assert_eq!(q.admit(2).err(), Some(Reject::Full));
    assert_eq!(q.admit(3).err(), Some(Reject::Invalid));
    assert!(q.choose(|_| Some(foreign)).is_err());
    assert!(q.members() == [a, b]);
    assert!(q.choose(|s| s.first().copied()).unwrap() == a);
    assert!(q.choose(|s| s.last().copied()).unwrap() == b);
    q.rotate(a).unwrap();
    assert!(q.members() == [b, a]);
    q.withdraw(a).unwrap();
    let fresh = q.admit(0).unwrap();
    assert!(q.choose(|_| Some(a)).is_err() && q.withdraw(a).is_err() && q.rotate(a).is_err());
    assert!(q.members() == [b, fresh] && a != fresh);
}
#[test]
fn independent_storage_and_policy() {
    normal::<Fifo<3>>();
    normal::<Flat<0>>();
}
#[test]
fn failed_changes_preserve_members_and_order() {
    let d = Domain::new();
    let mut sticky = Checked::<Flat<1>, 3, 2>::new(&d);
    assert_eq!(sticky.admit(0).err(), Some(Reject::Storage));
    assert!(sticky.members().is_empty());
    let mut lost = Checked::<Flat<2>, 3, 2>::new(&d);
    let a = lost.admit(0).unwrap();
    assert_eq!(lost.admit(1).err(), Some(Reject::Storage));
    assert!(lost.members() == [a]);
    let mut q = Checked::<Flat<3>, 3, 2>::new(&d);
    let (a, b) = (q.admit(0).unwrap(), q.admit(1).unwrap());
    assert_eq!(q.withdraw(b), Err(Reject::Storage));
    assert!(q.members() == [a, b]);
    q.withdraw(a).unwrap();
    assert!(q.members() == [b]);
    let mut q = Checked::<Flat<4>, 3, 2>::new(&d);
    let (a, b) = (q.admit(0).unwrap(), q.admit(1).unwrap());
    assert_eq!(q.rotate(a), Err(Reject::Storage));
    assert!(q.members() == [a, b]);
}
