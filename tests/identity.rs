use tinkertoy_rs::{
    controller::{Controller, Failure},
    events::{RegisterError, Registry},
    memory::*,
    runtime::{Id, Valve},
};

#[test]
fn e1_connection_and_rebinding() {
    for wrong in [false, true] {
        let mut r = Registry::new([100, 101, 102, 103]);
        let (mut live, other) = (Valve::new(), Valve::new());
        live.post(Id(1), 800).unwrap();
        assert_eq!(live.post(Id(2), 700), Ok(None));
        let s = if wrong { &other } else { &live };
        let result = r.unregister(Id(2), |i| s.busy(i));
        let id = live.complete().unwrap().1.unwrap();
        println!("{wrong} {result:?} {id:?} {:?}", r.lookup(id));
        assert_eq!(id, Id(2));
        assert_eq!(
            result,
            if wrong {
                Ok(())
            } else {
                Err(RegisterError::Busy)
            }
        );
        assert_eq!(r.lookup(id), if wrong { None } else { Some(102) });
    }
    let mut r = Registry::new([100, 101, 102, 103]);
    let mut s = Valve::new();
    s.post(Id(1), 800).unwrap();
    s.post(Id(2), 700).unwrap();
    r.register(Id(2), 105).unwrap();
    assert_eq!(r.lookup(s.complete().unwrap().1.unwrap()), Some(105));
}

#[test]
fn e2_slot_semantics() {
    let mut c =
        Controller::<_, Constant<8>, 2, 4, true>::new(Allocator::new(FreeList::<2>::new(128)), 2);
    c.create(64, 1, |b| Some(b.offset())).unwrap();
    let old = c.create(64, 3, |b| Some(b.offset())).unwrap();
    c.block().unwrap();
    c.kill(old).unwrap();
    let absent = c.wake(old);
    println!("vacant {absent:?}");
    assert_eq!(absent, Err(Failure::NotRunnable));
    let new = c.create(64, 3, |b| Some(b.offset())).unwrap();
    c.block().unwrap();
    let transition = (c.current(), c.wake(old), c.current());
    println!(
        "{old} {new} {:?} {:?} {:?}",
        transition.0, transition.1, transition.2
    );
    assert_eq!((old, new, transition), (1, 1, (Some(0), Ok(()), Some(1))));
    c.block().unwrap();
    assert_eq!(c.wake(new), Ok(()));
}

#[test]
fn e3_same_task_two_reads() {
    let mut c =
        Controller::<_, Constant<8>, 2, 4, true>::new(Allocator::new(FreeList::<2>::new(128)), 2);
    c.create(64, 1, |b| Some(b.offset())).unwrap();
    let task = c.create(64, 3, |b| Some(b.offset())).unwrap();
    c.block().unwrap();
    c.wake(task).unwrap(); // timeout cancels read A
    c.block().unwrap(); // read B
    assert_eq!(c.wake(task), Ok(())); // late completion of A, no restart
    assert_eq!(c.current(), Some(task));
}
