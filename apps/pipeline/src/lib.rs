#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    modules::{Bindings, ChannelStage, Inbox, Job, Pool, Stage, Step, Tasks},
    request::Queue,
    runtime::Id,
};

/// Exercise a bounded, two-task pipeline without exposing addresses to the application.
pub fn run<R: Bindings, Q: Queue<Job>, B: Pool, C: Tasks>() -> u8 {
    run_with::<R, Q, B, C, ChannelStage>()
}

pub fn run_with<R: Bindings, Q: Queue<Job>, B: Pool, C: Tasks, S: Stage<C>>() -> u8 {
    let mut input = Inbox::<R, Q, B>::default();
    let mut storage = S::Storage::default();
    let mut stage = S::bind(&mut storage);
    assert!(input.bind(Id(1), 1).is_ok());
    for sample in [17, 25] {
        assert!(input.post(Id(1), sample).is_ok());
    }
    let mut sum = 0;
    while let Some((handler, value)) = input.receive() {
        assert!(matches!(handler, 1));
        sum += stage.process(value);
    }
    assert!(input.remove(Id(1)).is_ok());
    sum
}
