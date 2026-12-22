#![no_std]
#![forbid(unsafe_code)]

use tt_api::Packets;
use tt_protocol::wire::translate;
/// Process one frame. A partial read or malformed request produces no reply.
#[inline(always)]
pub fn step(port: &mut impl Packets, input: &mut [u8; 32], output: &mut [u8; 64]) {
    if port.receive(input) {
        if let Some(n) = translate(input, output) {
            port.send(&output[..n]);
        }
    }
}
#[inline(always)]
pub fn run(port: &mut impl Packets) -> ! {
    let mut input = [0; 32];
    let mut output = [0; 64];
    loop {
        step(port, &mut input, &mut output)
    }
}
