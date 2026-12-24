#![no_std]
#![forbid(unsafe_code)]
use core::hint::black_box;
use tt_foundation::{
    port::irq::{Channel, Gate},
    stacks::Stacks,
    Console, Program,
};
fn verify(c: &Console) {
    let gate = Gate::new();
    gate.initialize().unwrap().publish();
    let entry = gate.enter().unwrap();
    assert!(gate.enter().is_none());
    let rx = Channel::<2>::new();
    let mut stacks = Stacks::<1, 4>::empty();
    let key = stacks.bind(0, 0, 16).unwrap();
    assert!(stacks.enter(key, 8) && stacks.detach(key, 8));
    let pending = stacks.hold(key).unwrap();
    let old = rx.start().unwrap();
    let late = old.notice();
    assert!(late.byte(black_box(1)) && old.cancel());
    assert!(!late.byte(2) && rx.start().is_none() && !stacks.retire(key));
    assert!(late.stopped() && old.retire().ok().unwrap().is_none());
    assert!(stacks.complete(&pending, |_| {}) && stacks.retire(key));
    let fresh = stacks.bind(0, 0, 16).unwrap();
    let mut dst = black_box([0u8; 2]);
    assert!(!stacks.complete(&pending, |_| dst[0] = 99) && dst[0] == 0);
    let new = rx.start().unwrap();
    let next = new.notice();
    assert!(next.byte(black_box(3)) && !late.byte(4) && next.byte(black_box(5)));
    assert!(!next.byte(6) && !new.cancel());
    let packet = new.retire().ok().unwrap().unwrap();
    dst.copy_from_slice(packet.bytes());
    assert!(black_box(dst) == [3, 5] && stacks.retire(fresh));
    let lost = rx.start().unwrap();
    core::mem::forget(lost);
    assert!(rx.start().is_none());
    entry.finish();
    c.write(b"STOP REUSE LATE LOST\n");
}
pub fn program() -> Program {
    Program::Events(&[verify])
}
