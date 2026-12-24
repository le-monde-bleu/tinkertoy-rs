#![no_std]
#![forbid(unsafe_code)]
use tt_foundation::{
    stacks::{Chain, Stacks},
    Console, Program,
};

fn verify(c: &Console) {
    let mut bank = Stacks::<2, 4>::empty();
    let mut bytes = core::hint::black_box([0u8; 32]);
    let key = bank.bind(1, 0, 16).unwrap();
    assert!(bank.enter(key, 8));
    assert!(!bank.retire(key));
    assert!(bank.detach(key, 8));
    let write = bank.hold(key).unwrap();
    assert!(!bank.retire(key));
    assert!(bank.complete(&write, |_| bytes[0] = 37));
    assert!(bank.retire(key));
    let fresh = bank.bind(0, 0, 16).unwrap();
    bytes[0] = 11;
    assert!(!bank.complete(&write, |_| bytes[0] = 99));
    assert!(!bank.retire(key) && bytes[0] == 11);
    assert!(bank.retire(fresh));
    let last = bank.bind(0, 0, 16).unwrap();
    assert!(bank.retire(last));
    assert!(bank.bind(0, 0, 16).is_none());
    c.write(b"REUSE LIMIT\n");
    let mut chain = Chain::<2>::empty();
    assert!(chain.push(256) && chain.push(128) && !chain.push(64));
    assert_eq!(chain.pop(), Some(128));
    assert_eq!(chain.pop(), Some(256));
    assert_eq!(chain.pop(), None);
    c.write(b"LIFO\n");
}
pub fn program() -> Program {
    Program::Events(&[verify])
}
