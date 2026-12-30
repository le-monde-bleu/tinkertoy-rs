//! Linked with the eight application rlibs only.
#![forbid(unsafe_code)]
#[test]
fn monitor() {
    use monitor::*;
    #[derive(Default)]
    struct Port(Vec<Watch>);
    impl SensorPort for Port {
        fn level(&self) -> u32 {
            20
        }
        fn post(&mut self, w: Watch) {
            self.0.push(w)
        }
        fn report(&mut self, w: Watch) -> bool {
            self.0.push(w);
            true
        }
        fn watch(&mut self, w: Watch) {
            self.0.push(w)
        }
    }
    let mut p = Port::default();
    read(&mut p, Watch::ForDry);
    notify(&mut p, Watch::ForDry);
    assert_eq!(p.0, [Watch::ForDry, Watch::ForDry, Watch::ForWet]);
}
#[test]
fn actuator() {
    struct Dry(bool);
    impl actuator::ValvePort for Dry {
        fn water(&self) -> u32 {
            0
        }
        fn set(&mut self, _: bool) -> bool {
            panic!()
        }
        fn alert(&mut self) {
            self.0 = true
        }
        fn acknowledge(&mut self) {
            panic!()
        }
        fn empty(&mut self) {}
    }
    let mut p = Dry(false);
    actuator::open(&mut p);
    assert!(p.0);
}
#[test]
#[should_panic(expected = "done after 3")]
fn gateway() {
    let n = std::cell::Cell::new(0);
    gateway::run(
        |out| {
            n.set(n.get() + 1);
            match n.get() {
                1 => None,
                2 => Some(65),
                3 => {
                    out[0] = 8;
                    Some(1)
                }
                _ => panic!(),
            }
        },
        |bytes| {
            assert_eq!(n.get(), 3);
            assert_eq!(bytes, [8]);
            panic!("done after 3")
        },
    )
}
#[test]
fn pipeline() {
    let mut input = Vec::new();
    pipeline::source(|v| input.push(v));
    let mut it = input.into_iter();
    pipeline::run(
        &mut std::collections::VecDeque::new(),
        |q| q.push_back(it.next().unwrap()),
        |q| q.pop_front(),
    );
    assert_eq!(it.next(), None)
}
#[test]
fn lifecycle() {
    let mut prev = 0;
    lifecycle::run(|i| {
        assert_eq!(i, prev + 1);
        prev = lifecycle::worker(prev as u8).into();
        prev
    });
    assert_eq!(prev, 6);
}
#[test]
fn thermal() {
    let mut alarms = vec![];
    thermal::run(
        |k| {
            alarms.push(k);
            k
        },
        |_| {},
    );
    assert_eq!(alarms, [2]);
}
#[test]
fn sampler() {
    let mut a = sampler::App::default();
    assert!(a.accept(&[0, 0]));
    let mut attempts = 0;
    a.retry(
        |app| {
            attempts += 1;
            app.accept(&4095u16.to_le_bytes())
        },
        |_| {},
    );
    assert_eq!(attempts, 2);
    assert!(a.take().is_none());
}
#[test]
fn edge() {
    let mut tag = 0;
    let mut inputs = vec![];
    let mut alarms = vec![];
    edge::run(
        0,
        |feedback| {
            inputs.push(feedback);
            feedback.unwrap_or(3300)
        },
        |v| {
            tag += 1;
            (tag, (v + 2).min(125))
        },
        |k, v| {
            thermal::report(k, v, |k| {
                alarms.push(k);
                k
            })
        },
        |_| {},
    );
    assert_eq!(inputs, [None, Some(0)]);
    assert_eq!(alarms, [2]);
}
