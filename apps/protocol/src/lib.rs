#![no_std]
#![forbid(unsafe_code)]
//! Wire formats used by the reference EmulationController (little endian ARM).
pub const MAGIC: u16 = 0x4657;
pub const MOISTURE: u16 = 3;
pub const WATER: u16 = 4;
pub const DRY: u16 = 5;
pub const WET: u16 = 6;
pub const ACK: u16 = 7;
pub const EMPTY: u16 = 8;
pub fn message(kind: u16, value: u32) -> [u8; 8] {
    let [a, b] = MAGIC.to_le_bytes();
    let [c, d] = kind.to_le_bytes();
    let [e, f, g, h] = value.to_le_bytes();
    [a, b, c, d, e, f, g, h]
}
pub fn decode([a, b, c, d, e, f, g, h]: [u8; 8]) -> Option<(u16, u32)> {
    (u16::from_le_bytes([a, b]) == MAGIC)
        .then_some((u16::from_le_bytes([c, d]), u32::from_le_bytes([e, f, g, h])))
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Watch {
    ForDry,
    ForWet,
}
impl Watch {
    pub fn sample(self, level: u32) -> Option<u16> {
        match self {
            Self::ForDry if level < 30 => Some(DRY),
            Self::ForWet if level > 50 => Some(WET),
            _ => None,
        }
    }
}
#[derive(Default)]
pub struct Gate(bool);
impl Gate {
    pub fn set(&mut self, open: bool) -> bool {
        core::mem::replace(&mut self.0, open) != open
    }
}

struct Output<'a>(&'a mut [u8], usize);
impl Output<'_> {
    fn append(&mut self, bytes: &[u8]) -> Option<()> {
        let end = self.1.checked_add(bytes.len())?;
        self.0.get_mut(self.1..end)?.copy_from_slice(bytes);
        self.1 = end;
        Some(())
    }
}
/// EmulationController places version in the low bits of a C++ bitfield.
/// Supports its short URI options and a four-byte opaque payload.
pub fn translate(frame: &[u8; 32], out: &mut [u8]) -> Option<usize> {
    if frame[0] & 3 != 1 {
        return None;
    }
    let method = match frame[1] {
        1 => "GET",
        2 => "POST",
        3 => "PUT",
        _ => return None,
    };
    let mut pos = 4 + usize::from(frame[0] >> 4);
    let (mut host, mut path, mut port) = (None, None, 80u16);
    let mut key = 0usize;
    loop {
        let h = *frame.get(pos)?;
        pos += 1;
        if h == 255 {
            break;
        }
        key += usize::from(h >> 4);
        let len = usize::from(h & 15);
        let bytes = frame.get(pos..pos + len)?;
        pos += len;
        if !matches!(key, 7) && bytes.iter().any(|b| !b.is_ascii_graphic()) {
            return None;
        }
        match key {
            3 => host = Some(bytes),
            7 => port = u16::from_be_bytes(bytes.try_into().ok()?),
            11 => path = Some(bytes),
            _ => return None,
        }
    }
    let payload = frame.get(pos..pos + 4)?;
    let mut dst = Output(out, 0);
    {
        // Host and path are already restricted to printable ASCII.
        for part in [
            method.as_bytes(),
            b" ",
            path?,
            b" HTTP/1.1\r\nHost: ",
            host?,
            b":",
        ] {
            dst.append(part)?;
        }
        let mut decimal = [0u8; 5];
        let mut start = decimal.len();
        loop {
            start -= 1;
            decimal[start] = b'0' + (port % 10) as u8;
            port /= 10;
            if port == 0 {
                break;
            }
        }
        dst.append(&decimal[start..])?;
        dst.append(b"\r\n\r\n")?;
    }
    dst.append(payload)?;
    Some(dst.1)
}

pub trait SensorPort {
    fn level(&self) -> u32;
    fn post(&mut self, watch: Watch);
    fn report(&mut self, watch: Watch) -> bool;
    fn watch(&mut self, watch: Watch);
}
pub trait Monitor {
    fn read(port: &mut impl SensorPort, watch: Watch);
    fn notify(port: &mut impl SensorPort, watch: Watch);
}

pub trait ValvePort {
    fn water(&self) -> u32;
    fn set(&mut self, open: bool) -> bool;
    fn alert(&mut self);
    fn acknowledge(&mut self);
    fn empty(&mut self);
}
pub trait Actuator {
    fn open(port: &mut impl ValvePort);
    fn close(port: &mut impl ValvePort);
    fn alert(port: &mut impl ValvePort);
}

pub trait Gateway {
    /// Return the initialized prefix length. Invalid lengths are discarded.
    fn handle(input: &[u8; 32], output: &mut [u8; 64]) -> Option<usize>;
}
