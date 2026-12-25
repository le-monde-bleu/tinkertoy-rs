use super::{decide, Map, Services, ACK, TAKE};
use tt_compose::*;

pub struct Local;
impl Handler<View, Create> for Local {
    fn run(v: &mut View, Create(id, p): Create) -> Outcome {
        Ok((urgent() && v.running.is_some_and(|(_, l)| p > l)).then_some(id))
    }
}
fn urgent() -> bool {
    !cfg!(any(feature = "coop", feature = "clock"))
}
pub struct Ruleset;
impl Rules for Ruleset {
    fn preempt(event: Event, _: bool) -> bool {
        urgent() && matches!(event, Event::Wake(_))
    }
}
schedule_profile!(pub Plan{Create=>Local,Block=>Standard,Wake=>Standard});
#[cfg(feature = "coop")]
impl Route<Yield> for Plan {
    type Handler = Standard;
}
#[cfg(feature = "clock")]
impl Route<Tick> for Plan {
    type Handler = Standard;
}
pub type Engine = Lifecycle<Fifo<2>, Ruleset, Plan, (), FreeList<2>, 2, 4, false>;
pub fn fresh() -> Engine {
    let mut t = Engine::new(Fifo::default(), Ruleset, FreeList::new(128), 1);
    assert!(t.create(64, 1, |_| true) == Ok(0));
    t
}
impl Map {
    pub fn activate(&mut self) {
        if self.engine.state(1) == Some(State::Vacant) {
            assert!(self.engine.create(64, 3, |_| true) == Ok(1));
        } else {
            self.engine.wake(1).unwrap()
        }
    }
    #[cfg(feature = "clock")]
    pub fn advance(&mut self) {
        if self.engine.state(1) == Some(State::Ready) {
            self.engine.tick()
        }
    }
}
#[inline(never)]
pub fn worker(io: &mut dyn Services) -> ! {
    let mut previous = 30;
    let mut serial = 0u8;
    loop {
        let packet = io.invoke(TAKE, 0);
        serial = serial.wrapping_add(1);
        assert!((packet >> 8) as u8 == serial);
        let response = decide(&mut previous, packet);
        let saved = core::hint::black_box([response; 4]);
        let reply = io.invoke(ACK, response);
        // Executes on the next wake. The saved frame must carry this task's reply.
        assert!(core::hint::black_box(saved) == [reply; 4]);
    }
}
