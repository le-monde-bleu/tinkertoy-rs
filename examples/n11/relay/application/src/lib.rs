#![no_std]
#![forbid(unsafe_code)]
use tt_compose::*;
use tt_startup::Console;
pub struct System;

#[cfg(feature = "array")]
#[derive(Default)]
struct Array([Option<(usize, usize)>; 2]);
#[cfg(feature = "array")]
impl Fits<2, 4> for Array {}
#[cfg(feature = "array")]
impl Ready for Array {
    #[inline(never)]
    fn push(&mut self, l: usize, id: usize, _: fn(usize, usize, usize) -> bool) {
        let slot = self.0.iter_mut().find(|s| s.is_none()).unwrap();
        *slot = Some((l, id));
    }
    fn remove(&mut self, _: usize, id: usize) {
        let at = self
            .0
            .iter()
            .position(|p| p.is_some_and(|(_, i)| i == id))
            .unwrap();
        self.0[at] = self.0[1];
        self.0[1] = None;
    }
    fn top(&self) -> Option<(usize, usize)> {
        self.0[0]
    }
}
#[cfg(feature = "array")]
type Storage = Array;
#[cfg(not(feature = "array"))]
type Storage = Fifo<2>;

struct Tag {
    slot: u8,
    valid: bool,
}
impl Properties for Tag {
    fn build(slot: u8, _: u8) -> Option<Self> {
        Some(Self { slot, valid: false })
    }
}
fn init(t: &mut Tag) -> bool {
    t.valid = true;
    true
}
struct Local;
impl Handler<View, Create> for Local {
    #[inline(never)]
    fn run(v: &mut View, Create(id, level): Create) -> Outcome {
        Ok(
            if cfg!(feature = "priority") && v.running.is_some_and(|(_, p)| level > p) {
                Some(id)
            } else {
                None
            },
        )
    }
}
struct Policy;
impl Rules for Policy {
    fn preempt(event: tt_compose::Event, _: bool) -> bool {
        cfg!(feature = "priority") && matches!(event, tt_compose::Event::Wake(_))
    }
}
schedule_profile!(Plan{Create=>Local,Block=>Standard,Wake=>Standard,Terminate=>Standard,Yield=>Standard});
#[cfg(not(feature = "compact"))]
impl Route<Tick> for Plan {
    type Handler = Standard;
}
type Engine = Lifecycle<Storage, Policy, Plan, Tag, FreeList<2>, 2, 4, false>;
fn fresh() -> Engine {
    Engine::new(Storage::default(), Policy, FreeList::new(128), 2)
}
#[cfg(not(feature = "pipeline"))]
fn exercise(mut send: impl FnMut(u8), mut pulse: impl FnMut()) {
    let mut t = fresh();
    let mut report = |t: &Engine| send(t.current().map_or(0xff, |id| id as u8));
    report(&t);
    t.create(64, 1, init).unwrap();
    report(&t);
    t.create(64, 3, init).unwrap();
    report(&t);
    t.block().unwrap();
    report(&t);
    t.block().unwrap();
    report(&t);
    t.wake(0).unwrap();
    report(&t);
    t.wake(1).unwrap();
    report(&t);
    t.yield_now();
    report(&t);
    for _ in 0..2 {
        let id = t.current().unwrap();
        t.exit(|tag| assert!(tag.valid && tag.slot as usize == id))
            .unwrap();
        report(&t);
    }
    #[cfg(not(feature = "compact"))]
    {
        t.create(64, 1, init).unwrap();
        t.create(64, 1, init).unwrap();
        report(&t);
        for _ in 0..2 {
            pulse();
            time_slice(&mut t);
            report(&t);
        }
        for _ in 0..2 {
            t.exit(|tag| assert!(tag.valid)).unwrap();
            report(&t);
        }
    }
    #[cfg(feature = "compact")]
    let _ = &mut pulse;
    send(0x7e);
}
#[cfg(not(any(feature = "pipeline", feature = "compact")))]
#[inline(never)]
fn time_slice(t: &mut Engine) {
    t.tick()
}

#[cfg(feature = "pipeline")]
struct Pair(Engine);
#[cfg(feature = "pipeline")]
impl Tasks for Pair {
    fn boot() -> Self {
        let mut t = fresh();
        t.create(64, 1, init).unwrap();
        t.create(64, 3, init).unwrap();
        assert!(t.current() == Some(1));
        Self(t)
    }
    fn suspend(&mut self) {
        self.0.block().unwrap()
    }
    fn resume(&mut self) {
        self.0.wake(1).unwrap()
    }
    fn replace(&mut self) {
        assert!(self.running() == 1);
        self.0.exit(|t| assert!(t.slot == 1)).unwrap();
        self.0.create(64, 3, init).unwrap();
    }
    fn running(&self) -> usize {
        self.0.current().unwrap()
    }
}
#[cfg(feature = "pipeline")]
fn exercise(mut send: impl FnMut(u8), _: impl FnMut()) {
    let mut bytes = [0];
    let (mut inbox, mut channel) = pipeline::<Registry<3>, Ring<Job>, Slots, Pair>(&mut bytes);
    inbox.bind(Id(1), 1).unwrap();
    for b in [17, 25] {
        inbox.post(Id(1), b).unwrap();
    }
    let mut result = 0;
    while let Some((entry, value)) = inbox.receive() {
        assert!(entry == 1);
        channel.start().unwrap();
        send(channel.state().0 as u8);
        assert!(channel.write(value) && channel.stop() && channel.release());
        assert!(channel.signal() == Notice::Queued);
        assert!(channel.dispatch(|_, v| result += v));
        send(channel.state().0 as u8);
    }
    inbox.remove(Id(1)).unwrap();
    send(result);
    send(0x7e);
}

impl tt_startup::System for System {
    const TIMER: bool = !cfg!(any(feature = "compact", feature = "pipeline"));
    fn start(mut io: impl Console) -> ! {
        let mut frame = [0u8; 16];
        let mut n = 0;
        exercise(
            |v| {
                frame[n] = v;
                n += 1
            },
            || {
                while io.poll() != Some(tt_startup::Event::Tick) {
                    core::hint::spin_loop()
                }
            },
        );
        for b in &frame[..n] {
            io.send(*b)
        }
        loop {
            core::hint::spin_loop()
        }
    }
}
#[cfg(test)]
mod tests;
