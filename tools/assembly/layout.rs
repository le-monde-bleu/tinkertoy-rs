#![no_std]
use core::mem::size_of;
use tinkertoy_rs::{
    controller::{Controller, Fields},
    memory::{Exact, Fixed},
    scheduler::{assembly::Assembler, Multi},
    task::{Dedicated, Task},
};
macro_rules! measure {
    ($name:ident,$ty:ty) => {
        #[no_mangle]
        pub static $name: [u8; size_of::<$ty>()] = [0; size_of::<$ty>()];
    };
}
measure!(stack_only,Task<Dedicated,Fields<(),()>>);
measure!(with_id,Task<Dedicated,Fields<u32,()>>);
measure!(with_both,Task<Dedicated,Fields<u32,u32>>);
type Raw = Multi<4, 4, true>;
measure!(raw, Raw);
use tinkertoy_rs::scheduler::assembly::{Countdown, Create, Standard, Tick};
tinkertoy_rs::schedule_profile!(Profile{Create=>Standard, Tick=>Countdown<Standard>});
measure!(assembled,Assembler<Raw,Profile>);
type App<T> = Controller<Fixed<64>, Exact, 4, 4, true, Raw, T>;
measure!(controller_min, App<Fields<(), ()>>);
measure!(controller_full, App<Fields<u32, u32>>);

use tinkertoy_rs::scheduler::{assembly::Fifo, RoundRobin, State};
type Trim<R, B> = Multi<4, 1, false, RoundRobin, Fifo<4>, R, B>;
measure!(fifo_all,Trim<usize,u16>);
measure!(fifo_no_clock,Trim<usize,()>);
measure!(fifo_no_rank,Trim<(),u16>);
measure!(fifo_bare,Trim<(),()>);
measure!(task_state,Task<Dedicated,(Fields<u32,u32>,State)>);
measure!(task_packed,Task<Dedicated,tinkertoy_rs::attributes::Packed>);
