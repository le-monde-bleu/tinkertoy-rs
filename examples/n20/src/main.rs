//! Two policy implementations. Neither knows a frame layout or imports the router.
#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_startup::{Console, Device, Policy, Trap};

#[cfg(not(feature = "local"))]
struct RoundTrip;
#[cfg(feature = "local")]
struct Local;
trait Decide {
    fn request(caller: usize, arg: u32) -> (usize, u32);
}
#[cfg(not(feature = "local"))]
impl Decide for RoundTrip {
    fn request(caller: usize, arg: u32) -> (usize, u32) {
        (caller ^ 1, arg + 1)
    }
}
#[cfg(feature = "local")]
impl Decide for Local {
    fn request(caller: usize, arg: u32) -> (usize, u32) {
        (caller, arg + 2)
    }
}
struct Demo<T>(core::marker::PhantomData<T>);
impl<T: Decide> Policy<2> for Demo<T> {
    const TIMER: bool = false;
    const RX: bool = false;
    const CUSTOM: bool = true;
    const STACKS: [usize; 2] = [1024, 768];
    fn boot() -> Self {
        Self(core::marker::PhantomData)
    }
    fn dispatch(&mut self, id: usize, r: Trap, arg: u32) -> (usize, u32) {
        if r == Trap::Service(16) {
            T::request(id, arg)
        } else {
            (id, u32::MAX)
        }
    }
    fn main(mut io: Device) -> ! {
        io.send(b'M');
        for n in [1, 2] {
            let result = io.call(16, n);
            io.send(b'0' + result as u8);
        }
        io.send(b'.');
        loop {
            core::hint::spin_loop()
        }
    }
    fn worker(mut io: Device) -> ! {
        loop {
            assert_eq!(io.current(), 1);
            io.send(b'W');
            io.call(16, 0);
        }
    }
}
#[cfg(feature = "local")]
type Selected = Demo<Local>;
#[cfg(not(feature = "local"))]
type Selected = Demo<RoundTrip>;
tt_startup::install!(crate::Selected, 2);
