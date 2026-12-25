use super::*;
#[test]
fn route() {
    let mut buf = [0; 16];
    let mut n = 0;
    exercise(
        |v| {
            buf[n] = v;
            n += 1
        },
        || {},
    );
    let (a, b) = if cfg!(feature = "priority") {
        (1, 0)
    } else {
        (0, 1)
    };
    let expected = if cfg!(feature = "pipeline") {
        &[0, 1, 0, 1, 42, 126][..]
    } else if cfg!(feature = "compact") {
        &[255, 0, a, b, 255, 0, a, b, a, 255, 126][..]
    } else {
        &[255, 0, a, b, 255, 0, a, b, a, 255, 0, 0, 1, 0, 255, 126][..]
    };
    assert_eq!(&buf[..n], expected);
}
#[test]
fn rejected_initializer_and_recycling() {
    let mut t = fresh();
    assert_eq!(t.create(64, 4, init), Err(Failure::InvalidLevel));
    assert_eq!(t.create(64, 1, |_| false), Err(Failure::InvalidEntry));
    assert_eq!(t.current(), None);
    for _ in 0..8 {
        assert_eq!(t.create(64, 1, init), Ok(0));
        assert_eq!(t.create(64, 1, init), Ok(1));
        assert_eq!(t.create(64, 1, init), Err(Failure::Full));
        for id in 0..2 {
            let mut seen = false;
            t.exit(|tag| {
                assert!(tag.valid && tag.slot == id);
                seen = true
            })
            .unwrap();
            assert!(seen);
        }
        assert_eq!(t.exit(|_| panic!()), Err(Failure::NotRunnable));
    }
}
#[test]
fn duplicate_wake_and_invalid_id() {
    let mut t = fresh();
    t.create(64, 1, init).unwrap();
    t.create(64, 1, init).unwrap();
    t.block().unwrap();
    t.wake(0).unwrap();
    let before = (t.current(), t.state(0), t.state(1));
    assert!(t.wake(0).is_err() && t.wake(2).is_err());
    assert_eq!(before, (t.current(), t.state(0), t.state(1)));
    assert_eq!(t.state(2), None);
    t.exit(|_| {}).unwrap();
    t.exit(|_| {}).unwrap();
    assert_eq!(t.current(), None);
}
struct Reject;
impl Handler<View, Create> for Reject {
    fn run(v: &mut View, Create(_, p): Create) -> Outcome {
        v.running = None;
        match p {
            0 => Err(Error::WrongState),
            3 => Ok(Some(55)),
            _ => Ok(None),
        }
    }
}
schedule_profile!(Refuse{Create=>Reject,Terminate=>Standard});
#[test]
fn rejected_candidate_returns_stack() {
    let mut t = Lifecycle::<Storage, Policy, Refuse, Tag, FreeList<2>, 2, 4, false>::new(
        Storage::default(),
        Policy,
        FreeList::new(128),
        2,
    );
    assert_eq!(t.create(64, 1, init), Ok(0));
    for p in [0, 3, 0, 3] {
        assert_eq!(t.create(64, p, init), Err(Failure::NotRunnable));
        assert_eq!(t.state(1), Some(State::Vacant));
        assert_eq!(t.current(), Some(0));
    }
    assert_eq!(t.create(64, 1, init), Ok(1));
}
struct Broken(bool);
impl Fits<2, 4> for Broken {}
impl Ready for Broken {
    fn push(&mut self, _: usize, _: usize, _: fn(usize, usize, usize) -> bool) {
        self.0 = true
    }
    fn remove(&mut self, _: usize, _: usize) {}
    fn top(&self) -> Option<(usize, usize)> {
        self.0.then_some((0, 1))
    }
}
#[test]
#[should_panic(expected = "not ready")]
fn vacant_queue_candidate_stops() {
    let mut t = Lifecycle::<Broken, Policy, Plan, Tag, FreeList<2>, 2, 4, false>::new(
        Broken(false),
        Policy,
        FreeList::new(128),
        2,
    );
    let _ = t.create(64, 1, init);
}
#[test]
fn bounded_inbox_retains_accepted_jobs() {
    let mut m = tt_compose::Inbox::<Registry<3>, Shift<Job>, Slots>::default();
    let id = Id(1);
    m.bind(id, 1).unwrap();
    for _ in 0..4 {
        m.post(id, 5).unwrap();
        m.post(id, 6).unwrap();
        assert!(m.post(id, 7).is_err() && m.remove(id).is_err());
        assert_eq!(m.receive(), Some((1, 5)));
        assert_eq!(m.receive(), Some((1, 6)));
        assert_eq!(m.receive(), None);
    }
    m.remove(id).unwrap();
}
#[cfg(feature = "pipeline")]
#[test]
fn replace_worker() {
    let mut pair = Pair::boot();
    for _ in 0..5 {
        pair.replace();
        assert_eq!(pair.running(), 1);
    }
}

struct Full;
impl Default for Full {
    fn default() -> Self {
        Self
    }
}
impl Queue<Job> for Full {
    fn push(&mut self, _: Job) -> bool {
        false
    }
    fn pop(&mut self) -> Option<Job> {
        None
    }
}
#[test]
fn queue_rejection_refunds_pool() {
    let mut m = Inbox::<Registry<3>, Full, Slots>::default();
    m.bind(Id(1), 1).unwrap();
    for _ in 0..8 {
        assert_eq!(m.post(Id(1), 7), Err(Rejected::Queue));
    }
    assert!(m.receive().is_none());
    m.remove(Id(1)).unwrap();
}
