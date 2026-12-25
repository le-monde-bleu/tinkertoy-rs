#![forbid(unsafe_code)]
use crate::assembly::Assemble;
use core::marker::PhantomData;
use tinkertoy_rs::{
    modules::{Bindings, Job, Pool, Tasks},
    request::Queue,
};

pub struct Pipeline<R, Q, P, T>(PhantomData<(R, Q, P, T)>);

impl<R: Bindings, Q: Queue<Job>, P: Pool, T: Tasks> Assemble for Pipeline<R, Q, P, T> {
    type Product = fn() -> u8;
    fn assemble() -> Self::Product {
        application::run::<R, Q, P, T>
    }
}

pub(crate) fn pipeline() -> u8 {
    crate::assembly::assemble::<crate::system::System>()()
}
