#![no_std]
#![forbid(unsafe_code)]
// This downstream fixture checks feature unification. No compact protocol is installed.
#[cfg(all(feature = "closed-session", feature = "shift"))]
compile_error!("closed sessions have no notification queue");

use tinkertoy_rs::{
    events::Registry,
    modules::{ChannelStage, Job, Slots, Stage, Step, Tasks},
    request::Shift,
};

// A downstream decorator owns no global state and cannot return a borrowed sample.
pub struct Metered;
struct Counted<'a, S>(S, &'a mut usize);
impl<S: Step> Step for Counted<'_, S> {
    fn process(&mut self, value: u8) -> u8 {
        let result = self.0.process(value);
        *self.1 += 1;
        result
    }
}
impl<C: Tasks> Stage<C> for Metered {
    type Storage = ([u8; 1], usize);
    fn bind(s: &mut Self::Storage) -> impl Step {
        Counted(<ChannelStage as Stage<C>>::bind(&mut s.0), &mut s.1)
    }
}

#[path = "../../../../systems/common/assembly.rs"]
mod assembly;
#[path = "../../../../systems/common/jobs.rs"]
mod jobs;
#[cfg(feature = "dynamic")]
type Control = tinkertoy_rs::modules::Dynamic;
#[cfg(not(feature = "dynamic"))]
type Control = fixed::Fixed<scan::Scan>;
mod system {
    use super::*;
    pub type System = jobs::Pipeline<Registry<3>, Shift<Job>, Slots, Control>;
}
pub fn pair() -> (u8, u8) {
    type Second = jobs::Pipeline<Registry<3>, Shift<Job>, Slots, Control, Metered>;
    (jobs::pipeline(), assembly::assemble::<Second>()())
}

#[cfg(test)]
mod tests {
    use super::*;
    use control::Session;
    use tinkertoy_rs::{
        interaction::*,
        request::Ring,
        transfer::{Draining, OneShot, Tagged},
    };

    #[test]
    fn two_recipes() {
        assert_eq!(pair(), (42, 42));
    }

    #[test]
    fn two_live_bindings() {
        let mut a = [0];
        let mut b = ([0], 0);
        {
            let mut plain = <ChannelStage as Stage<Control>>::bind(&mut a);
            let mut other = <Metered as Stage<Control>>::bind(&mut b);
            assert_eq!(plain.process(17), 17);
            assert_eq!(other.process(25), 25);
            assert_eq!(plain.process(42), 42);
            assert_eq!(other.process(0), 0);
        }
        assert_eq!(b.1, 2);
    }

    fn retry(s: &mut impl Session) {
        for (op, value) in [(1, 0), (2, 77), (5, 0), (3, 0), (4, 0)] {
            assert!(s.command(op, 1, value))
        }
        assert_eq!(s.try_consume(1, |_| None::<u8>), None);
        assert_eq!(s.try_consume(1, Some), Some((77, 77)));
        assert_eq!(s.try_consume(1, Some), None);
    }
    #[test]
    fn two_transports() {
        let mut a = [[0]; 2];
        let mut b = [[0]; 1];
        retry(&mut control::Sessions::pair(&mut a));
        retry(&mut control::WithQueue::<1, Shift<_>>::new(&mut b));
    }
    #[test]
    fn peer_pairs() {
        type Port<W> = Endpoint<W, Ring<Message>, false, 1>;
        let mut a = Port::<Tagged>::connect::<CleanSession>();
        let mut b = Port::<OneShot>::connect::<SingleTerminal>();
        let mut c = Port::<Draining>::connect::<OrderedBarrier>();
        for id in [a.begin(0, 1), b.begin(0, 1), c.begin(0, 1)] {
            assert_eq!(id, Ok(1))
        }
        a.tick();
        b.tick();
        c.tick();
        assert_eq!(a.begin(0, 1), Ok(2));
        assert_eq!(b.begin(0, 1), Err(Error::Busy));
        assert_eq!(c.begin(0, 1), Err(Error::Busy));
        assert!(!b.response(0, 99));
        assert!(c.barrier(1));
        assert_eq!(b.begin(0, 1), Ok(2));
        assert_eq!(c.begin(0, 1), Ok(2));
    }
}
