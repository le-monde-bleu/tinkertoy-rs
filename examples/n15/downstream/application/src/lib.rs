#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{modules::Pool, request::Queue};
#[cfg(feature = "dma")]
use tt_dispatch::Dma;
use tt_dispatch::{Action::*, Binding as B, Request::*, *};
use tt_protection::Delivery;
#[cfg(any(
    all(feature = "event", feature = "held"),
    all(feature = "alarm", feature = "meter")
))]
compile_error!("conflicting execution models");

const POST: u8 = 41;
const FETCH: u8 = 42;
const FINISH: u8 = 43;
const LEVEL_RECEIPT: u8 = 44;
const TOTAL: u8 = 45;
const SINGLE: bool = cfg!(any(feature = "event", feature = "meter", feature = "alarm"));
const HOLD: bool = cfg!(feature = "held");
pub struct System;
#[derive(Default)]
pub struct State {
    job: u32,
    done: u32,
    #[cfg(feature = "stats")]
    count: u8,
}
pub struct Audit;
impl Injector<State, usize> for Audit {
    fn inject(&mut self, _s: &mut State, _from: usize, _to: &mut usize) {
        #[cfg(feature = "stats")]
        if *_to == 0 && _from == 1 {
            _s.count = _s.count.wrapping_add(1)
        }
    }
}
impl Mapper<Context> for State {
    type Next = usize;
    fn route(&mut self, r: Request, c: &mut Context) -> usize {
        let v = c.argument(0).unwrap();
        let next = match r {
            Receive => return c.caller(),
            Service(POST) if self.job == 0 && self.done == 0 && v > 0 && v != DENIED => {
                self.job = v;
                c.peer()
            }
            Service(FETCH) => {
                c.reply(self.job);
                return c.caller();
            }
            Service(FINISH) if self.job != 0 && v == self.job => {
                let word = core::mem::take(&mut self.job);
                if HOLD {
                    self.done = word;
                }
                c.peer()
            }
            Service(LEVEL_RECEIPT) if v != 0 && v == self.done => {
                self.done = 0;
                Some(c.caller())
            }
            #[cfg(feature = "stats")]
            Service(TOTAL) => {
                c.reply(self.count as u32);
                return c.caller();
            }
            _ => return usize::MAX,
        };
        c.reply(v);
        next.unwrap()
    }
}
fn worker(io: &mut dyn Services) -> ! {
    loop {
        let word = io.invoke(FETCH, 0);
        assert!(word != 0 && word != DENIED);
        assert!(io.invoke(FINISH, word) == word);
    }
}
impl tt_dispatch::System for System {
    type Map = State;
    type Hook = Audit;
    const RX: bool = true;
    const WORKER: Option<fn(&mut dyn Services) -> !> = if SINGLE { None } else { Some(worker) };
    const TABLE: &'static [B] = if SINGLE {
        &[
            B(Receive, 1, Local),
            #[cfg(feature = "bad-switch")]
            B(Service(POST), 1, WakePeer),
        ]
    } else {
        &[
            B(Receive, 3, Local),
            B(Service(POST), 1, WakePeer),
            B(Service(FETCH), 2, Local),
            B(Service(FINISH), 2, Park),
            #[cfg(feature = "held")]
            B(Service(LEVEL_RECEIPT), 1, Local),
            #[cfg(feature = "stats")]
            B(Service(TOTAL), 1, Local),
        ]
    };
    fn init() -> (State, Audit) {
        (State::default(), Audit)
    }
    fn start(io: &mut impl Input) -> ! {
        assert!(io.invoke(99, 0) == DENIED && io.invoke(FETCH, 0) == DENIED);
        if cfg!(feature = "meter") {
            let mut pool = meter_app::Store::default();
            let mut x = meter_app::acquire();
            for v in &mut x {
                let i = pool.put(*v).unwrap();
                *v = pool.take(i).unwrap()
            }
            io.send(meter_app::evaluate(x));
            loop {
                core::hint::spin_loop()
            }
        }
        if cfg!(feature = "alarm") {
            io.send(0x77);
            loop {
                if let Some(Event::Byte(v)) = io.poll() {
                    alarm(v, |x| io.send(x))
                }
            }
        }
        water(io)
    }
}
fn alarm(v: u8, mut emit: impl FnMut(u8)) {
    use tt_interfaces::{modules::Scheduler, Id};
    #[cfg(feature = "fifo")]
    let mut q = local_policy::Fifo::default();
    #[cfg(not(feature = "fifo"))]
    let mut q = tt_urgent::Urgent::default();
    assert!(q.post(Id(1), 1) == Ok(Some(Id(1))));
    assert!(q.post(Id(2), 1) == Ok(None));
    if v >= 80 {
        assert!(q.post(Id(3), 1) == Ok(None))
    }
    while let Some((1, Some(id))) = q.complete() {
        for x in [87, 70, 39 + id.0, 0, v, 0, 0, 0] {
            emit(x)
        }
    }
}

// Two slots retain the previous and current samples in observation order.
#[inline(never)]
fn stage(pair: [u8; 2]) -> [u8; 2] {
    let mut p = meter_app::Store::default();
    let mut q = meter_app::Buffer::default();
    for b in pair {
        assert!(q.push(p.put(b).unwrap()));
    }
    assert!(p.put(255).is_none() && !q.push(usize::MAX));
    core::array::from_fn(|_| p.take(q.pop().unwrap()).unwrap())
}
fn faults(d: &mut Delivery<HOLD>) -> u8 {
    let old = d.issue(0).unwrap();
    assert!(d.cancel(old) && !d.give(old) && d.issue(0).is_none());
    assert!(d.stop(old) && d.give(old) && !d.give(old));
    let mut returned = 1;
    let x = d.issue(0).unwrap();
    assert!(!d.write(old, 99) && !d.notice(old));
    let y = d.issue(1).unwrap();
    assert!(d.issue(0).is_none() && d.issue(1).is_none());
    for (r, v) in [(x, 30), (y, 29)] {
        assert!(d.write(r, v) && d.stop(r) && d.give(r) && d.notice(r));
        returned += 1;
    }
    assert!(d.commit(x, |_| None).is_none());
    let first = d.commit(x, Some).unwrap();
    assert!(first.byte == 30);
    #[cfg(feature = "held")]
    {
        let mut bad = first;
        bad.request = y;
        assert!(!d.ack(bad) && d.commit(y, Some).is_none() && d.pending() == Some(first));
        assert!(d.ack(first) && !d.ack(first));
    }
    let second = d.commit(y, Some).unwrap();
    assert!(second.byte == 29);
    #[cfg(feature = "held")]
    assert!(d.ack(second) && d.pending().is_none());
    returned
}
fn water(io: &mut impl Input) -> ! {
    let mut buffers = [[0]; 2];
    let mut d = Delivery::<HOLD>::new(&mut buffers).unwrap();
    let mut returns = faults(&mut d);
    io.send(0x73);
    io.send(returns);
    let mut previous = 30;
    let mut n = 0u8;
    loop {
        let v = match io.poll() {
            Some(Event::Byte(v)) if v <= 125 => v,
            None => continue,
            _ => {
                io.send(0xff);
                continue;
            }
        };
        let [prior, v] = stage([previous, v]);
        let Some(r) = d.issue(0) else {
            io.send(0xfe);
            continue;
        };
        assert!(d.write(r, v) && d.notice(r) && d.stop(r) && d.give(r));
        returns = returns.wrapping_add(1);
        let record = d
            .commit(r, |b| Some(0xa0 + u8::from(prior >= 30 && b < 30)))
            .unwrap();
        let word = ((r.serial() as u32) << 16) | ((record.byte as u32) << 8) | record.goal as u32;
        if !SINGLE {
            assert!(io.invoke(POST, word) == word);
            assert!(io.invoke(LEVEL_RECEIPT, word ^ 1) == DENIED);
            if HOLD {
                assert!(io.invoke(LEVEL_RECEIPT, word) == word);
            }
            assert!(io.invoke(LEVEL_RECEIPT, word) == DENIED);
        }
        #[cfg(feature = "held")]
        {
            assert!(d.pending() == Some(record) && d.ack(record) && d.pending().is_none())
        }

        previous = record.byte;
        n = n.wrapping_add(1);
        for b in [record.goal, n, returns] {
            io.send(b)
        }
        if !SINGLE && cfg!(feature = "stats") {
            let count = io.invoke(TOTAL, 0);
            io.send(count as u8)
        }
    }
}
#[test]
fn check_lanes() {
    for v in [0, 29, 30, 125] {
        assert_eq!(stage([30, v]), [30, v])
    }
    assert_eq!(
        faults(&mut Delivery::<HOLD>::new(&mut [[0]; 2]).unwrap()),
        3
    );
}
#[test]
fn check_receipt() {
    if SINGLE {
        return;
    }
    let mut r = Router::<System>::boot();
    for (caller, id, v, out) in [
        (0, POST, 7, (1, 7)),
        (1, FINISH, 8, (1, DENIED)),
        (1, FINISH, 7, (0, 7)),
        (0, LEVEL_RECEIPT, 6, (0, DENIED)),
        (0, LEVEL_RECEIPT, 7, (0, if HOLD { 7 } else { DENIED })),
        (0, LEVEL_RECEIPT, 7, (0, DENIED)),
    ] {
        assert_eq!(r.dispatch(caller, Service(id), v), out)
    }
}
