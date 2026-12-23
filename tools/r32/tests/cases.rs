#![forbid(unsafe_code)]
use iot_pool::Bitmap;
use tinkertoy_rs::{
    events::{RegisterError::Busy, Registry},
    identity::{Domain, Ticket},
    interaction::Delivery,
    interfaces::{modules::Scheduler, Pool},
    modules::Sampler,
    request::Ring,
    runtime::{Id, Sensor, Valve},
    transfer::{Channel, Notice, Phase, Tagged},
};

#[test]
fn case_e1() {
    let mut live = Domain::<Sensor, _>::bind(Registry::new([10, 11, 12, 13]));
    let mut other = Domain::<Sensor, _>::bind(Registry::new([10, 11, 12, 13]));
    assert_eq!(live.post(Id(1), 900), Ok(Some(11)));
    assert_eq!(live.post(Id(3), 800), Ok(Some(13)));
    other.unregister(Id(1)).unwrap();
    assert_eq!(live.unregister(Id(1)), Err(Busy));
    assert_eq!(live.rebind_idle(Id(1), 21), Err(Busy));
    assert_eq!(live.complete(), Some((800, None)));
    assert_eq!(live.unregister(Id(1)), Err(Busy));
    assert_eq!(live.complete(), Some((900, None)));
    live.unregister(Id(1)).unwrap();
    assert!(live.post(Id(1), 700).is_err());
    live.rebind_idle(Id(1), 21).unwrap();
    assert_eq!(live.post(Id(1), 700), Ok(Some(21)));
    assert_eq!(live.complete(), Some((700, None)));
}
fn second(recycle: bool) {
    let mut buf = [0];
    let mut s = Sampler::<Tagged, Ring<Ticket>>::new(&mut buf);
    s.start().unwrap();
    assert_eq!(s.signal(), Notice::Queued);
    if recycle {
        s.restart()
    } else {
        assert!(s.cancel())
    }
    assert!(s.write(78) && s.stop() && s.release());
    s.start().unwrap();
    assert!(s.write(79) && s.stop() && s.release());
    assert!(!s.dispatch(|_, _| panic!()));
    assert_eq!(s.state(), (0, Phase::Waiting, None));
    assert_eq!(s.signal(), Notice::Queued);
    assert!(s.dispatch(|_, v| assert_eq!(v, 79)));
    assert_eq!(s.state(), (1, Phase::Free, Some(79)));
    assert!(!s.dispatch(|_, _| panic!()));
}
#[test]
fn case_e2() {
    second(true)
}
#[test]
fn case_e3() {
    second(false)
}

#[derive(Default)]
struct Fault {
    first: bool,
    wrong: bool,
    pool: Bitmap<2>,
}
impl Pool for Fault {
    fn put(&mut self, v: u8) -> Option<usize> {
        if core::mem::take(&mut self.first) {
            return None;
        }
        self.pool.put(v)
    }
    fn take(&mut self, k: usize) -> Option<u8> {
        self.pool.take(k).map(|v| v + u8::from(self.wrong))
    }
}
#[test]
fn case_e4() {
    let mut app = demo_sampler::App;
    let mut p = Fault {
        first: true,
        ..Default::default()
    };
    let mut d = Delivery::default();
    assert_eq!(
        d.poll(|| u32::from_le_bytes([17, 9, 1, 78]), &mut app, &mut p),
        None
    );
    assert_eq!(d.poll(|| panic!(), &mut app, &mut p), Some([17, 9, 1, 78]));
    assert_eq!(d.poll(|| 0, &mut app, &mut p), None);
}
#[test]
fn case_e5() {
    let mut app = demo_sampler::App;
    let mut p = Fault {
        wrong: true,
        ..Default::default()
    };
    let mut d = Delivery::default();
    assert_eq!(
        d.poll(|| u32::from_le_bytes([16, 1, 0, 78]), &mut app, &mut p),
        Some([254, 1, 0, 0])
    );
    p.wrong = false;
    assert_eq!(
        d.poll(|| u32::from_le_bytes([16, 2, 0, 77]), &mut app, &mut p),
        Some([16, 2, 0, 77])
    );
}
#[test]
fn case_e6() {
    let mut buf = [0];
    let mut s = Sampler::<Tagged, Ring<Ticket>>::new(&mut buf);
    s.start().unwrap();
    assert!(s.cancel() && !s.release() && s.start().is_err());
    assert!(s.write(78) && s.stop() && !s.write(79) && s.start().is_err());
    assert!(s.release() && !s.release());
    s.start().unwrap();
    assert!(s.write(80));
    assert_eq!(s.signal(), Notice::Queued);
    assert!(!s.dispatch(|_, _| panic!()));
    assert!(s.stop() && s.release() && s.dispatch(|_, v| assert_eq!(v, 80)));
}
#[test]
fn case_e7() {
    let (mut a, mut b) = ([0], [0]);
    let mut x = Channel::<Tagged>::new(&mut a).unwrap();
    let mut y = Channel::<Tagged>::new(&mut b).unwrap();
    let mut u = x.submit().unwrap();
    let mut v = y.submit().unwrap();
    u.bytes()[0] = 78;
    v.bytes()[0] = 79;
    let back = y.give_back(u.stop()).unwrap_err();
    assert!(!x.returned() && !y.returned());
    x.give_back(back).unwrap();
    y.give_back(v.stop()).unwrap();
    assert_eq!(x.advance_device(), Notice::Queued);
    assert_eq!(y.advance_device(), Notice::Queued);
    assert_eq!(x.poll(), Some([78]));
    assert_eq!(y.poll(), Some([79]));
}
#[derive(Default)]
struct Silent(Valve);
impl Scheduler<4> for Silent {
    fn busy(&self, _: Id) -> bool {
        false
    }
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        self.0.post(id, sp)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        self.0.complete()
    }
}
#[test]
fn case_e8() {
    let mut d = Domain::<Silent, _>::bind(Registry::new([10, 11, 12, 13]));
    d.post(Id(1), 900).unwrap();
    for _ in 0..2 {
        assert_eq!(d.post(Id(3), 800), Ok(None))
    }
    assert_eq!(d.unregister(Id(1)), Err(Busy));
    for _ in 0..2 {
        assert_eq!(d.unregister(Id(3)), Err(Busy));
        assert_eq!(d.rebind_idle(Id(3), 23), Err(Busy));
        assert_eq!(d.complete(), Some((900, Some(13))));
    }
    assert_eq!(d.unregister(Id(3)), Err(Busy));
    assert_eq!(d.complete(), Some((900, None)));
    d.rebind_idle(Id(3), 23).unwrap();
    assert_eq!(d.post(Id(3), 700), Ok(Some(23)));
    // Admission failure must not create a phantom occurrence. Use a
    // different ID so the negative check cannot pass via a duplicate.
    let mut accepted = 0;
    while d.post(Id(1), 600).is_ok() {
        accepted += 1;
        assert!(accepted < 16);
    }
    assert!(accepted > 0);
    assert!(d.post(Id(2), 500).is_err());
    d.unregister(Id(2)).unwrap();
    for _ in 0..accepted {
        assert_eq!(d.complete(), Some((700, Some(11))));
    }
    assert_eq!(d.complete(), Some((700, None)));
    d.unregister(Id(1)).unwrap();
    d.unregister(Id(3)).unwrap();
}
