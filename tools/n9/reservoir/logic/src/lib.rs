#![no_std]
#![forbid(unsafe_code)]
use native_requests::{assembly::assemble, Reading, SingleFlight};
use tinkertoy_rs::{
    request::Ring,
    task::{dispatch, Call, Mapper, Request},
};
include!("../link.rs");
include!(concat!(env!("OUT_DIR"), "/observed.rs"));
const ARCH: u8 = if cfg!(target_arch = "arm") {
    1
} else if cfg!(target_arch = "x86") {
    2
} else {
    0
};
const _: () = {
    let actual = describe(if cfg!(feature = "target-drift") {
        ARCH + 1
    } else {
        ARCH
    });
    let mut i = 0;
    while i < 2 {
        let mut j = 0;
        while j < 3 {
            assert!(
                OBSERVED[i][j] == actual[i][j],
                "host-target connection mismatch"
            );
            j += 1;
        }
        i += 1;
    }
};
pub type Buffer<T> = Ring<T>;
pub type Store = tinkertoy_rs::modules::Slots;
type Device = SingleFlight<Buffer<Reading>>;
pub fn acquire() -> [u8; 2] {
    let mut dev = assemble::<Device>();
    let mut other = assemble::<Device>();
    assert!(dev.start(30) && other.start(70));
    for _ in 0..3 {
        dev.tick();
        other.tick();
    }
    // Forwarding to an independent domain must not deliver even at equal sequence.
    assert_eq!(dev.forward_to(&mut other), None);
    assert_eq!(other.sample(), None);
    assert_eq!(other.deliver(), Some(70));
    // The forwarded packet is consumed. Restart before the actual two readings.
    dev.restart();
    let mut values = core::hint::black_box([30, 29]);
    for value in &mut values {
        assert!(dev.start(*value));
        for _ in 0..3 {
            dev.tick();
        }
        *value = dev.deliver().unwrap();
    }
    values
}
struct RequestWord(u32);
impl Call for RequestWord {
    fn argument(&self, n: usize) -> Option<u32> {
        (n == 0).then_some(self.0)
    }
    fn reply(&mut self, x: u32) {
        self.0 = x
    }
}
struct Confirm(Option<u32>);
impl Mapper<RequestWord> for Confirm {
    type Next = bool;
    fn route(&mut self, r: Request, c: &mut RequestWord) -> bool {
        if r != Request::Service(41) || self.0.is_none() || self.0 != c.argument(0) {
            return false;
        }
        self.0 = None;
        c.reply(0xa1);
        true
    }
}
fn detect(_: Link<SAMPLE, ALARM>, [a, b]: [u8; 2]) -> bool {
    a >= 30 && b < 30
}
fn acknowledge(_: Link<ALARM, ACK>, value: u8) -> u8 {
    let mut pending = Confirm(Some(value as u32));
    let mut word = RequestWord(core::hint::black_box(value as u32));
    assert!(dispatch(
        &mut pending,
        &mut word,
        Request::Service(41),
        |_, _| {}
    ));
    word.0 as u8
}
pub fn evaluate(samples: [u8; 2]) -> u8 {
    if !detect(DATA, samples) {
        return 0;
    }
    if cfg!(feature = "direct") {
        return 0xa0;
    }
    #[cfg(feature = "swap")]
    let binding = DATA;
    #[cfg(not(feature = "swap"))]
    let binding = CONFIRM;
    acknowledge(binding, samples[1])
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn wrong_instance() {
        assert_eq!(acquire(), [30, 29]);
    }
    #[test]
    fn descriptor_does_not_prove_execution() {
        // Negative control: a user-defined flow can ignore a well-typed declaration.
        fn local_only(input: [u8; 2]) -> u8 {
            if detect(DATA, input) {
                0xa0
            } else {
                0
            }
        }
        assert_eq!(OBSERVED, describe(ARCH));
        assert_eq!(local_only([30, 29]), 0xa0);
        if !cfg!(feature = "direct") {
            assert_eq!(OBSERVED[1], [ALARM, ACK, ARCH]);
            assert_ne!(local_only([30, 29]), evaluate([30, 29]));
        }
    }
    #[test]
    fn threshold() {
        assert_eq!(
            evaluate([30, 29]),
            if cfg!(feature = "direct") { 0xa0 } else { 0xa1 }
        );
        for pair in [[29, 28], [29, 30], [30, 30]] {
            assert_eq!(evaluate(pair), 0)
        }
    }
    #[test]
    fn reject_retry_duplicate() {
        let mut pending = Confirm(Some(29));
        let mut w = RequestWord(29);
        assert!(!dispatch(
            &mut pending,
            &mut w,
            Request::Service(42),
            |_, _| {}
        ));
        w.0 = 28;
        assert!(!dispatch(
            &mut pending,
            &mut w,
            Request::Service(41),
            |_, _| {}
        ));
        assert_eq!(pending.0, Some(29));
        w.0 = 29;
        assert!(dispatch(
            &mut pending,
            &mut w,
            Request::Service(41),
            |_, _| {}
        ));
        assert_eq!(w.0, 0xa1);
        w.0 = 29;
        assert!(!dispatch(
            &mut pending,
            &mut w,
            Request::Service(41),
            |_, _| {}
        ));
    }
}
