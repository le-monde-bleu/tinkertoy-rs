//! The host has no hardware entry. Exercise the actual event policy with a scalar RX stream.
#![forbid(unsafe_code)]
#![allow(unexpected_cfgs, dead_code)]
extern crate self as tt_startup;
extern crate temperature as application;
extern crate tt_startup as machine;
pub use ::machine::{Action, Context, Device, Handler, Policy, Trap, DEFAULT};
use std::cell::RefCell;
use std::collections::VecDeque;
fn invoke(_: u8, _: u32) -> u32 {
    unreachable!()
}
fn write(_: &[u8]) {
    unreachable!()
}
fn idle() -> ! {
    unreachable!()
}
type Schedule = urgent::Urgent;
#[path = "../../../../systems/common/events.rs"]
mod events;
thread_local! {static RX: RefCell<VecDeque<u8>> = RefCell::default();}
fn request(s: &mut events::State, t: Trap, arg: u32) -> Action {
    s.handle(
        Context {
            current: 0,
            sp: 512,
            offset: 256,
            read: || RX.with(|q| q.borrow_mut().pop_front()),
        },
        t,
        arg,
    )
}
fn submit(s: &mut events::State, v: u32) -> Action {
    RX.with(|q| q.borrow_mut().extend(tinkertoy_rs::wire::message(40, v)));
    request(s, Trap::Receive, 0)
}
#[test]
fn arrival_between_uart_reply_and_return() {
    let mut s = events::State::boot();
    assert!(matches!(submit(&mut s, 90), Action::Enter(_)));
    for slot in [2, 3] {
        assert!(matches!(
            request(&mut s, Trap::Service(17), slot),
            Action::Run(0, 0)
        ));
    }
    for _ in 0..2 {
        assert!(matches!(
            request(&mut s, Trap::Service(18), 0),
            Action::Return(Some(_))
        ));
    }
    assert!(matches!(submit(&mut s, 21), Action::Run(0, 0)));
    assert!(matches!(submit(&mut s, 33), Action::Run(0, 0)));
    assert_eq!(s.level, 90);
    assert!(matches!(
        request(&mut s, Trap::Service(18), 0),
        Action::Return(Some(_))
    ));
    assert_eq!(s.level, 21);
    assert!(matches!(
        request(&mut s, Trap::Service(18), 0),
        Action::Return(None)
    ));
}
