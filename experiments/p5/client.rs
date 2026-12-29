#![no_std]
#![forbid(unsafe_code)]
mod scan;
use scan::Scan;
use tt_modules::{
    schedule_profile,
    scheduler::{assembly::*, Multi, RoundRobin, State::*},
    task::{Dedicated, Level, Task},
};

schedule_profile!(OnHigher { Create => Higher });
schedule_profile!(OnKeep { Create => Keep });
schedule_profile!(Timed { Create => Higher, Tick => Standard });

type Queues = Multi<2, 4, true>;

fn create_pair<S: Schedule<2, 4, true> + Handle<Create>>(mut s: S, expected: usize) {
    assert_eq!(s.send(Create(0, 0)), Ok(Some(0)));
    assert_eq!(s.send(Create(1, 3)), Ok(Some(expected)));
    assert_eq!(s.current(), Some(expected));
    assert_eq!(s.state(expected), Some(Running));
    assert_eq!(s.state(1 - expected), Some(Ready));
    assert_eq!([s.level(0), s.level(1)], [Some(0), Some(3)]);
}
fn clock(s: &mut impl Handle<Tick>) -> Outcome {
    s.send(Tick)
}
struct Feedback;
impl tt_modules::scheduler::Rules for Feedback {
    fn quantum(level: usize, default: u16) -> u16 {
        if level == 3 {
            1
        } else {
            default
        }
    }
    fn demote(level: usize) -> bool {
        level > 0
    }
}

pub fn verify() {
    // Same routes, different policy: expiry at level 3 demotes to the
    // back of level 2 and reloads that level's budget.
    let mut feedback =
        Assembler::<_, Timed>::new(Multi::<2, 4, true, Feedback>::with_rules(3, Feedback));
    assert_eq!(feedback.send(Create(0, 3)), Ok(Some(0)));
    assert_eq!(feedback.send(Create(1, 2)), Ok(Some(0)));
    assert_eq!(clock(&mut feedback), Ok(Some(1)));
    assert_eq!(
        (feedback.level(0), feedback.remaining(0)),
        (Some(2), Some(3))
    );

    create_pair(Assembler::<_, OnHigher>::new(Queues::new(1)), 1);
    create_pair(Assembler::<_, OnKeep>::new(Queues::new(1)), 0);
    create_pair(Scan::empty(), 1);
    let mut s = Assembler::<_, Timed>::new(Queues::new(2));
    let t = Task::new(Dedicated { slot: 0 }, Level(1), ());
    assert_eq!(create_ranked(&mut s, 0, &t), Ok(Some(0)));
    assert_eq!(clock(&mut s), Ok(Some(0)));
    assert_eq!(s.remaining(0), Some(1));
}
#[test]
fn substitutions() {
    verify()
}

#[cfg(missing_higher)]
fn reject() {
    clock(&mut Assembler::<_, OnHigher>::new(Queues::new(1)));
}
#[cfg(missing_keep)]
fn reject() {
    clock(&mut Assembler::<_, OnKeep>::new(Queues::new(1)));
}
#[cfg(missing_scan)]
fn reject() {
    clock(&mut Scan::empty());
}
#[cfg(unranked)]
fn reject() {
    let t = Task::new(Dedicated { slot: 0 }, (), ());
    let _ = create_ranked(&mut Queues::new(1), 0, &t);
}
#[cfg(too_small)]
fn reject() {
    let _ = Multi::<2, 4, true, RoundRobin, Fifo<1>>::assemble(1, RoundRobin, Fifo::default());
}

type Basic = Multi<4, 1, false, RoundRobin, Fifo<4>, (), ()>;
type Sliced = Multi<4, 1, false, RoundRobin, Fifo<4>, (), u16>;
#[used]
pub static P5_LAYOUT: [u32; 5] = [
    core::mem::size_of::<Scan>() as u32,
    core::mem::size_of::<Queues>() as u32,
    core::mem::size_of::<Assembler<Queues, OnHigher>>() as u32,
    core::mem::size_of::<Basic>() as u32,
    core::mem::size_of::<Sliced>() as u32,
];
