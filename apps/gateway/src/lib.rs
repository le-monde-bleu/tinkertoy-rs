#![no_std]
#![forbid(unsafe_code)]
use irrigation_protocol::{translate, Gateway};
pub struct App;
impl Gateway for App {
    fn handle(frame: &[u8; 32], out: &mut [u8; 64]) -> Option<usize> {
        translate(frame, out)
    }
}
