#![cfg_attr(target_os = "none", no_std, no_main)]
#[cfg(not(target_os = "none"))]
fn main() {
    println!("Use tools/build.py for the LM3S811EVB target")
}
#[cfg(target_os = "none")]
#[allow(dead_code)]
mod board;
#[cfg(target_os = "none")]
const ROLE: u8 = 2;
#[cfg(target_os = "none")]
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(target_os = "none")]
type State = board::Gateway;
#[cfg(target_os = "none")]
fn init() -> (State, usize) {
    let g = board::make_gateway();
    let sp = g.0.threads[1].stack.sp;
    (g, sp)
}
#[cfg(target_os = "none")]
fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
