use tinkertoy_rs::{
    events::{RegisterError, Registry},
    modules::*,
    request::{Queue, Shift},
    runtime::Id,
};

#[test]
fn late_binding_busy_and_isolation() {
    type I = Inbox<Registry<3>, Shift<Job>, Slots>;
    let mut a = I::default();
    let mut b = I::default();
    for i in [&mut a, &mut b] {
        assert_eq!(i.bind(Id(0), 1), Err(RegisterError::Invalid));
        assert_eq!(i.bind(Id(1), 0), Err(RegisterError::Invalid));
        assert_eq!(i.post(Id(1), 1), Err(Rejected::Missing));
        i.bind(Id(1), 11).unwrap();
    }
    a.post(Id(1), 0).unwrap();
    a.post(Id(1), 255).unwrap();
    b.remove(Id(1)).unwrap();
    assert_eq!(a.post(Id(1), 1), Err(Rejected::Storage));
    assert_eq!(a.remove(Id(1)), Err(RegisterError::Busy));
    assert_eq!(a.receive(), Some((11, 0)));
    assert_eq!(a.remove(Id(1)), Err(RegisterError::Busy));
    a.bind(Id(1), 22).unwrap();
    assert_eq!(a.receive(), Some((22, 255)));
    a.remove(Id(1)).unwrap();
    assert_eq!(a.receive(), None);
}

#[derive(Default)]
struct Single(Option<Job>);
impl Queue<Job> for Single {
    fn push(&mut self, j: Job) -> bool {
        if self.0.is_some() {
            return false;
        }
        self.0 = Some(j);
        true
    }
    fn pop(&mut self) -> Option<Job> {
        self.0.take()
    }
}
#[test]
fn rejection_rolls_back_pool_and_binding() {
    let mut i = Inbox::<Registry<3>, Single, Slots>::default();
    i.bind(Id(1), 1).unwrap();
    i.bind(Id(2), 2).unwrap();
    i.post(Id(1), 9).unwrap();
    for _ in 0..256 {
        assert_eq!(i.post(Id(2), 8), Err(Rejected::Queue))
    }
    i.remove(Id(2)).unwrap();
    assert_eq!(i.receive(), Some((1, 9)));
    i.post(Id(1), 7).unwrap();
    assert_eq!(i.receive(), Some((1, 7)));
}

#[test]
fn pool_rejects_unknown_and_double_return() {
    let mut p = Slots::default();
    let a = p.put(2).unwrap();
    let b = p.put(3).unwrap();
    assert_ne!(a, b);
    assert_eq!(p.take(usize::MAX), None);
    assert_eq!(p.take(b), Some(3));
    assert_eq!(p.take(b), None);
    assert_eq!(p.take(a), Some(2));
}
