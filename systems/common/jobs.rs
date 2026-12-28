#![forbid(unsafe_code)]
use crate::assembly::Assemble;
use core::marker::PhantomData;
use tinkertoy_rs::{
    modules::{Bindings, ChannelStage, Job, Pool, Stage, Tasks},
    request::Queue,
};

pub struct Pipeline<R, Q, P, T, S = ChannelStage>(PhantomData<(R, Q, P, T, S)>);

impl<R: Bindings, Q: Queue<Job>, P: Pool, T: Tasks, S: Stage<T>> Assemble
    for Pipeline<R, Q, P, T, S>
{
    type Product = fn() -> u8;
    fn assemble() -> Self::Product {
        application::run_with::<R, Q, P, T, S>
    }
}

pub(crate) fn pipeline() -> u8 {
    crate::assembly::assemble::<crate::system::System>()()
}
