//! ARM-only operation harness. Each exported entry uses the same register ABI.
#![no_std]
#![no_main]
use core::mem::{size_of, MaybeUninit};
use tinkertoy_rs::{
    memory::{Buddy, FreeList},
    scheduler::{assembly::{Lazy, Order, PolicyMaker}, Linked, Ready},
};
use tt_resource_guards::{CheckedBook, CheckedReady};
use tt_contracts::request::Ring;
use tt_control::WithQueue;

struct Levels;
impl PolicyMaker for Levels {
    fn create(&mut self, _: usize) -> Order { |_,_,_| false }
}

type Raw = PROVIDER;
type Queue = SELECTED;
type Control = WithQueue<'static, 2, Ring<KEY>>;

#[no_mangle]
pub static SIZES: [usize; 8]=[
    size_of::<Control>(), size_of::<Raw>(), size_of::<Queue>(),
    size_of::<FreeList<4>>(), size_of::<CheckedBook<FreeList<4>,4>>(),
    size_of::<Buddy<1>>(), size_of::<CheckedBook<Buddy<1>,4>>(), size_of::<Ring<KEY>>()
];

#[no_mangle]
extern "C" fn initialize(q:&mut MaybeUninit<Queue>) -> usize {
    q.write(CONSTRUCTOR);
    size_of::<Queue>()
}
#[no_mangle]
extern "C" fn enqueue(q:&mut Queue,level:usize,id:usize){
    q.push(level,id,|_,_,_|false)
}
#[no_mangle]
extern "C" fn select_head(q:&Queue)->usize {
    q.top().map_or(0,|(level,id)|1+id+level*4)
}
#[no_mangle]
extern "C" fn withdraw(q:&mut Queue,level:usize,id:usize){
    q.remove(level,id)
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! { loop {core::hint::spin_loop()} }
