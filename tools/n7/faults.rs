#![forbid(unsafe_code)]
#[path = "../kit/systems/field/stage.rs"]
mod stage;
use tinkertoy_rs::{
    modules::{Pool, Slots},
    request::{Queue, Ring},
};

#[derive(Default)]
struct Reverse(Vec<usize>);
impl Queue<usize> for Reverse {
    fn push(&mut self, x: usize) -> bool {
        self.0.push(x);
        true
    }
    fn pop(&mut self) -> Option<usize> {
        self.0.pop()
    }
}
#[derive(Default)]
struct Bad<const MODE: u8>(Slots);
impl<const MODE: u8> Pool for Bad<MODE> {
    fn put(&mut self, x: u8) -> Option<usize> {
        if MODE == 1 {
            Some(0)
        } else {
            self.0.put(x)
        }
    }
    fn take(&mut self, k: usize) -> Option<u8> {
        let x = self.0.take(k);
        match MODE {
            2 => x.map(|v| v + 1),
            3 => x.or(Some(0)),
            _ => x,
        }
    }
}
#[test]
fn valid() {
    assert_eq!(stage::run::<Ring<usize>, Slots>([58, 83]), Ok([58, 83]));
}
#[test]
fn reversed() {
    assert_eq!(
        stage::run::<Reverse, Slots>([58, 83]),
        Err(stage::Fault::Order)
    );
}
#[test]
fn key() {
    assert_eq!(
        stage::run::<Ring<usize>, Bad<1>>([58, 83]),
        Err(stage::Fault::Key)
    );
}
#[test]
fn corrupt() {
    assert_eq!(
        stage::run::<Ring<usize>, Bad<2>>([58, 83]),
        Err(stage::Fault::Corrupt)
    );
}
#[test]
fn duplicate() {
    assert_eq!(
        stage::run::<Ring<usize>, Bad<3>>([58, 83]),
        Err(stage::Fault::Duplicate)
    );
}
