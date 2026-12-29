#![forbid(unsafe_code)]
use tt_modules::{
    execution::*,
    scheduler::{
        assembly::{Create, Handle},
        Error as ScheduleError, Multi, State,
    },
};
extern "C" fn handler() -> ! {
    loop {
        core::hint::spin_loop()
    }
}

// Downstream registry, keyed by ID rather than indexed by the largest ID.
#[derive(Default)]
struct Sparse([Option<(usize, Handler)>; 3]);
impl Bindings for Sparse {
    fn lookup(&self, id: usize) -> Option<Handler> {
        self.0
            .iter()
            .flatten()
            .find(|(k, _)| *k == id)
            .map(|(_, h)| *h)
    }
    fn bind(&mut self, id: usize, h: Option<Handler>) -> Result<(), Error> {
        let at = self
            .0
            .iter()
            .position(|e| matches!(e,Some((k,_)) if *k==id));
        let i = match (at, h) {
            (Some(i), _) => i,
            (None, None) => return Err(Error::Missing),
            (None, Some(_)) => self.0.iter().position(Option::is_none).ok_or(Error::Full)?,
        };
        self.0[i] = h.map(|entry| (id, entry));
        Ok(())
    }
}
fn nested<R: Bindings>(registry: R) {
    let mut e = Events::<_, 2, 2, true>::new(registry);
    assert!(matches!(e.complete(), Err(Error::Idle)));
    assert!(matches!(e.post(0), Err(Error::Invalid)));
    assert!(matches!(e.post(1), Err(Error::Missing)));
    for i in 1..=3 {
        e.bind(i, Some(handler)).unwrap()
    }
    assert!(e.post(1).unwrap().is_some());
    assert!(e.post(2).unwrap().is_some());
    assert!(matches!(e.post(3), Err(Error::Depth)));
    assert_eq!(e.current(), 2);
    // A full parent stack still permits queued siblings.
    assert!(e.post(1).unwrap().is_none());
    assert!(e.post(2).unwrap().is_none());
    assert!(matches!(e.post(2), Err(Error::Full)));
    assert_eq!(e.bind(1, None), Err(Error::Busy));
    assert!(e.complete().unwrap().is_some());
    assert_eq!(e.current(), 2);
    assert!(e.complete().unwrap().is_none());
    assert_eq!(e.current(), 1);
    assert!(e.complete().unwrap().is_some());
    assert_eq!(e.current(), 1);
    assert!(e.complete().unwrap().is_none());
    assert_eq!(e.current(), 0);
    e.bind(1, None).unwrap();
    assert!(matches!(e.post(1), Err(Error::Missing)));
}
#[test]
fn registry_replacement_and_bounds() {
    nested(Registry([None; 4]));
    nested(Sparse::default());
}
#[test]
fn cooperative_fifo_preserves_pending() {
    let mut e = Events::<_, 1, 2, false>::new(Registry([
        None,
        Some(handler),
        Some(handler),
        Some(handler),
    ]));
    assert!(e.post(1).unwrap().is_some());
    for i in [2, 3] {
        assert!(e.post(i).unwrap().is_none());
    }
    assert_eq!(e.bind(2, None), Err(Error::Busy));
    for i in [2, 3] {
        assert!(e.complete().unwrap().is_some());
        assert_eq!(e.current(), i);
    }
    assert!(e.complete().unwrap().is_none());
}
#[test]
fn boot_and_deferred_admission() {
    let mut tasks = [Thread {
        entry: (),
        stack: 512,
        priority: 0,
        ready: true,
    }; 12];
    tasks[11].ready = false;
    tasks[11].priority = 1;
    tasks[11].stack = 640;
    assert_eq!(stacks::<_, 12, 2>(&tasks)[11], 640);
    let mut s = start(&tasks, Multi::<12, 2, true>::new(1)).unwrap();
    assert_eq!(s.state(11), Some(State::Vacant));
    assert_eq!(s.send(Create(11, 1)), Ok(Some(11)));
    assert!(matches!(start(&tasks, s), Err(ScheduleError::WrongState)));
    tasks[11].ready = true;
    assert!(matches!(
        start(&tasks, Multi::<12, 2, true>::new(1)),
        Err(ScheduleError::WrongState)
    ));
    tasks[0].ready = false;
    assert!(matches!(
        start(&tasks, Multi::<12, 2, false>::new(1)),
        Err(ScheduleError::WrongState)
    ));
}
