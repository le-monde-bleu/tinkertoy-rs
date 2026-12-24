#![no_std]
#![forbid(unsafe_code)]
use core::hint::black_box;
use tt_foundation::{port::irq::Packet, Console, Program};
const STAGED: bool = true;
fn verify(c: &Console) {
    let mut target = black_box([0u8; 32]);
    let mut input = black_box(1u8..33);
    for chunk in target.chunks_mut(8) {
        if STAGED {
            let p = Packet::<8>::poll(chunk.len(), || input.next());
            chunk.copy_from_slice(p.bytes());
        } else {
            for slot in chunk {
                *slot = input.next().unwrap();
            }
        }
    }
    let target = black_box(target);
    for (i, b) in target.iter().enumerate() {
        assert!(*b == i as u8 + 1)
    }
    c.write(b"COPY32\n");
}
pub fn program() -> Program {
    Program::Events(&[verify])
}
