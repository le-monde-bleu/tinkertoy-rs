//! Platform-independent part of the foundation. No dependency on a router,
//! application, allocator or OS task type.
#![no_std]
#![deny(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]
#![allow(unexpected_cfgs)]
#[derive(Debug, PartialEq, Eq)]
pub enum Event {
    Byte(u8),
    Tick,
    Overrun,
}

pub trait Console {
    fn fail(&self) -> !;
    fn send(&mut self, byte: u8);
    fn poll(&mut self) -> Option<Event>;
    fn yield_now(&mut self);
}

/// The second task can yield but has no UART handle. Both tasks are permanent.
pub trait System {
    const TIMER: bool = false;
    const RX: bool = false;
    const WORKER: Option<fn(fn()) -> !> = None;
    fn start(console: impl Console) -> !;
}

/// A single statically reserved stack. The header is outside this range.
#[derive(Clone, Copy)]
pub struct Window<const F: usize, const A: usize> {
    base: usize,
    len: usize,
}
impl<const F: usize, const A: usize> Window<F, A> {
    pub fn new(base: usize, len: usize) -> Self {
        Self { base, len }
    }
    pub fn frame(self, sp: usize) -> bool {
        sp % A == 0
            && self.base <= usize::MAX - self.len
            && self.len >= F
            && sp.wrapping_sub(self.base) <= self.len - F
    }
    pub fn payload(self, sp: usize, addr: usize, len: usize) -> bool {
        self.frame(sp)
            && addr >= sp + F
            && addr
                .checked_add(len)
                .is_some_and(|end| end <= self.base + self.len)
    }
}

/// Scalar policy input. Never carries a frame, a stack address or a capability.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Trap {
    Tick,
    Receive,
    Service(u8),
}

/// Injected by the final image. N and the stack description are compile-time data.
pub trait Policy<const N: usize>: Sized {
    const TIMER: bool;
    const RX: bool;
    const CUSTOM: bool;
    const STACKS: [usize; N];
    fn boot() -> Self;
    fn dispatch(&mut self, current: usize, trap: Trap, arg: u32) -> (usize, u32);
    fn main(io: Device) -> !;
    fn worker(io: Device) -> !;
}

#[cfg(target_arch = "arm")]
pub const DEFAULT: usize = 1024;
#[cfg(not(target_arch = "arm"))]
pub const DEFAULT: usize = 4096;
// Preserve the ARM stack prefix used by existing images, independent of any heap.
pub const GAP: usize = if cfg!(target_arch = "arm") { 16 } else { 0 };

/// Private prefix table is the only source of frame windows.
pub struct Layout<const N: usize>([usize; N]);
impl<const N: usize> Layout<N> {
    pub const fn new(sizes: [usize; N]) -> Self {
        assert!(N > 0);
        let mut ends = [0; N];
        let mut i = 0;
        let mut offset = 0;
        while i < N {
            let bytes = sizes[i];
            assert!(
                bytes >= 512 && bytes <= 65536 && bytes % 16 == 0,
                "invalid stack geometry"
            );
            offset += bytes + GAP;
            ends[i] = offset;
            i += 1;
        }
        Self(ends)
    }
    pub const fn bytes(&self) -> usize {
        self.0[N - 1]
    }
    pub fn window<const F: usize, const A: usize>(&self, base: usize, id: usize) -> Window<F, A> {
        let start = if id == 0 { 0 } else { self.0[id - 1] };
        Window::new(base + start, self.0[id] - start - GAP)
    }
}

/// Policy returns an index only. The caller already checked the live frame.
/// Commit both fields only after the suspended destination has been validated.
#[cfg(any(tt_board_arm, tt_board_ia32, test))]
struct Frames<const N: usize> {
    current: usize,
    saved: [usize; N],
}
#[cfg(any(tt_board_arm, tt_board_ia32, test))]
impl<const N: usize> Frames<N> {
    #[inline(always)]
    fn select(
        &mut self,
        sp: usize,
        next: usize,
        valid: impl FnOnce(usize, usize) -> bool,
    ) -> Option<usize> {
        if next >= N {
            return None;
        }
        if self.current == next {
            return Some(sp);
        }
        let restore = self.saved[next];
        if !valid(next, restore) {
            return None;
        }
        self.saved[self.current] = sp;
        self.current = next;
        Some(restore)
    }
}

/// The task entry receives this handle from the machine. No constructor is exported.
pub struct Device {
    #[allow(dead_code)]
    pair: bool,
}

#[cfg(any(tt_board_arm, tt_board_ia32))]
#[path = "../port.rs"]
#[allow(unsafe_code)]
mod port;
#[cfg(any(tt_board_arm, tt_board_ia32))]
pub use port::{pass, Arena, Machine};

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn geometry() {
        let l = Layout::new([512, 1024, 768]);
        assert_eq!(l.bytes(), 2304 + 3 * GAP);
        let w = l.window::<64, 8>(4096, 1);
        let low = 4096 + 512 + GAP;
        assert!(w.frame(low) && w.frame(low + 960));
        assert!(!w.frame(low - 8) && !w.frame(low + 968) && !w.frame(low + 1));
        assert!(!w.payload(low, low + 56, 8) && w.payload(low, low + 64, 960));
    }
    #[test]
    fn checked_handoff() {
        let mut f = Frames {
            current: 0,
            saved: [100, 200, 300],
        };
        assert_eq!(f.select(120, usize::MAX, |_, _| panic!()), None);
        assert_eq!(f.select(120, 1, |_, _| false), None);
        assert_eq!((f.current, f.saved), (0, [100, 200, 300]));
        assert_eq!(f.select(120, 2, |i, p| i == 2 && p == 300), Some(300));
        assert_eq!(f.select(320, 0, |i, p| i == 0 && p == 120), Some(120));
        assert_eq!((f.current, f.saved), (0, [120, 200, 320]));
    }
}
