// Commands encode an operation (high nibble), client bit and 3-bit generation.
#![forbid(unsafe_code)]
#[derive(Default, Clone, Copy)]
struct Cells([u8; 2]);
impl Cells {
    fn get(&self, i: usize) -> u8 {
        self.0[i]
    }
    fn put(&mut self, i: usize, v: u8) {
        self.0[i] = v
    }
}
#[cfg(feature = "swap")]
#[derive(Default)]
struct Packed(u16);
#[cfg(feature = "swap")]
impl Packed {
    fn get(&self, i: usize) -> u8 {
        (self.0 >> (8 * i)) as u8
    }
    fn put(&mut self, i: usize, v: u8) {
        let mut bytes = self.0.to_le_bytes();
        bytes[i] = v;
        self.0 = u16::from_le_bytes(bytes)
    }
}
#[cfg(feature = "swap")]
type Ready = Packed;
#[cfg(not(feature = "swap"))]
type Ready = Cells;
#[cfg(not(feature = "small"))]
type Slots = Cells;
#[cfg(feature = "small")]
#[derive(Default)]
struct Slots;
#[cfg(feature = "small")]
impl Slots {
    fn get(&self, _: usize) -> u8 {
        0
    }
}

// A rejected action leaves all state untouched. Phases 0/1/2/3 occupy the high nibble.
fn ready(v: u8, op: u8) -> Option<u8> {
    match (op, v) {
        (0, 0) => Some(1),
        (1, 1) => Some(0),
        _ => None,
    }
}
#[cfg(not(feature = "small"))]
fn stack(v: u8, op: u8, g: u8) -> Option<u8> {
    match (op, v >> 4) {
        (2, 0) if g > v => Some(16 + g),
        (3, 1) if v == 16 + g => Some(32 + g),
        (4, 2) if v == 32 + g => Some(g),
        _ => None,
    }
}
#[cfg(not(feature = "small"))]
fn loan(v: u8, op: u8, g: u8) -> Option<u8> {
    match (op, v >> 4) {
        (5, 0) if g > v => Some(16 + g),
        (6, 1) if v == 16 + g => Some(32 + g),
        (7, 1 | 2) if v & 7 == g => Some(48 + g),
        (8, 3) if v == 48 + g => Some(g),
        (9, 1) if v == 16 + g => Some(v),
        _ => None,
    }
}
#[cfg(feature = "a")]
mod a;
#[cfg(feature = "b")]
mod b;
#[cfg(feature = "c")]
mod c;
#[cfg(feature = "d")]
mod d;
#[cfg(feature = "a")]
pub use a::System;
#[cfg(feature = "b")]
pub use b::System;
#[cfg(feature = "c")]
pub use c::System;
#[cfg(feature = "d")]
pub use d::System;
impl System {
    pub fn step(&mut self, b: u8) -> u8 {
        let i = ((b >> 3) & 1) as usize;
        if self.execute(i, b >> 4, b & 7) {
            0x80 | (b & 15)
        } else {
            0x40 | (b & 15)
        }
    }
}
