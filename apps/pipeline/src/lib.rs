#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    modules::{Bindings, Inbox, Job, Pool, Sampler, Tasks},
    request::{Queue, Ring},
    runtime::Id,
    transfer::{Notice, OneShot},
};

/// Exercise a bounded, two-task pipeline without exposing addresses to the application.
pub fn run<R: Bindings, Q: Queue<Job>, B: Pool, C: Tasks>() -> u8 {
    let mut input = Inbox::<R, Q, B>::default();
    let mut bytes = [0];
    let mut channel = Sampler::<OneShot, Ring<()>, { u32::MAX }, C>::new(&mut bytes);
    input.bind(Id(1), 1).unwrap();
    for sample in [17, 25] {
        input.post(Id(1), sample).unwrap();
    }
    let mut sum = 0;
    while let Some((handler, value)) = input.receive() {
        assert_eq!(handler, 1);
        channel.start().unwrap();
        assert!(channel.write(value) && channel.stop() && channel.release());
        assert!(channel.signal() == Notice::Queued);
        assert!(channel.dispatch(|_, v| sum += v));
    }
    input.remove(Id(1)).unwrap();
    sum
}
