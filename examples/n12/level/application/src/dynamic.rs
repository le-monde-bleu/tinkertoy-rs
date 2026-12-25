use super::Map;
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
    pub fn schedule(&mut self, r: super::Request, _: &super::Context) -> usize {
        use super::Request::*;
        match r {
            Service(super::SUBMIT) => self.activate(),
            Service(super::ACK) => self.engine.block().unwrap(),
            #[cfg(feature = "coop")]
            Service(super::YIELD) => self.engine.yield_now(),
            #[cfg(feature = "clock")]
            Tick => self.advance(),
            _ => {}
        }
        self.engine.current().unwrap()
    }
    fn activate(&mut self) {
        if self.engine.state(1) == Some(State::Vacant) {
            assert!(self.engine.create(64, 3, |_| true) == Ok(1));
        } else {
            self.engine.wake(1).unwrap()
        }
    }
    #[cfg(feature = "clock")]
    fn advance(&mut self) {
        if self.engine.state(1) == Some(State::Ready) {
            self.engine.tick()
        }
    }
}
