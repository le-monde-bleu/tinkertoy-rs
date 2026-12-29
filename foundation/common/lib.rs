//! Platform-independent part of the foundation. No dependency on a router,
//! application, allocator or OS task type.
#![no_std]
#![deny(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]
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
        F != 0
            && A.is_power_of_two()
            && sp % A == 0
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

/// Numeric observations only. Neither this snapshot nor a caller-supplied
/// address can be passed back as a restore target.
pub struct Context {
    pub current: usize,
    pub sp: usize,
    pub offset: usize,
    pub read: fn() -> Option<u8>,
}
pub type Handler = extern "C" fn() -> !;
pub enum Action {
    Run(usize, u32),
    Enter(Handler),
    Return(Option<Handler>),
    Retire(usize),
    Discard {
        slot: usize,
        next: usize,
    },
    Restart {
        slot: usize,
        next: usize,
        result: u32,
    },
}

/// A nested return always consumes the most recent machine-owned frame.
struct Parents<const D: usize>([usize; D]);
impl<const D: usize> Parents<D> {
    fn push(&mut self, sp: usize) -> bool {
        if sp == 0 {
            return false;
        }
        let Some(p) = self.0.iter_mut().find(|p| **p == 0) else {
            return false;
        };
        *p = sp;
        true
    }
    fn pop(&mut self) -> Option<usize> {
        self.0
            .iter_mut()
            .rev()
            .find(|p| **p != 0)
            .map(core::mem::take)
    }
    fn empty(&self) -> bool {
        self.0.first().copied().unwrap_or(0) == 0
    }
}
/// Injected by the final image. N and the stack description are compile-time data.
pub trait Policy<const N: usize>: Sized {
    /// Opt in to explicit interrupt actions instead of the console mailbox.
    const DIRECT: bool = false;
    const DEFER_WORKERS: bool = false;
    const DEPTH: usize = 0;
    fn greet(_base: u32, _write: fn(&[u8])) {}
    fn handle(&mut self, _ctx: Context, _trap: Trap, _arg: u32) -> Action {
        unreachable!()
    }
    const TIMER: bool;
    const RX: bool;
    const CUSTOM: bool = false;
    const STACKS: [usize; N];
    fn boot() -> Self;
    fn dispatch(&mut self, _: usize, _: Trap, _: u32) -> (usize, u32) {
        unreachable!()
    }
    fn main(io: Device) -> !;
    fn worker(_: Device) -> ! {
        unreachable!()
    }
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
    fn dormant(&self, slot: usize) -> bool {
        slot != 0 && slot != self.current && self.saved.get(slot) == Some(&0)
    }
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
        if restore == 0 || !valid(next, restore) {
            return None;
        }
        self.saved[self.current] = sp;
        self.current = next;
        Some(restore)
    }
}

/// At most one pending byte and one coalesced tick. Overrun supersedes the byte.
#[cfg(any(tt_board_arm, tt_board_ia32, test))]
struct Inbox<const R: usize, const T: usize> {
    rx: [u16; R],
    tick: [bool; T],
}
#[cfg(any(tt_board_arm, tt_board_ia32, test))]
impl<const R: usize, const T: usize> Inbox<R, T> {
    const EMPTY: u16 = 257;
    fn new() -> Self {
        Self {
            rx: [Self::EMPTY; R],
            tick: [false; T],
        }
    }
    fn push(&mut self, b: u8) {
        if let Some(v) = self.rx.first_mut() {
            *v = if *v == Self::EMPTY { b as u16 } else { 258 };
        }
    }
    fn tick(&mut self) {
        self.tick.fill(true)
    }
    fn poll(&mut self) -> u32 {
        if let Some(v) = self.rx.first_mut() {
            if *v != Self::EMPTY {
                return core::mem::replace(v, Self::EMPTY) as u32;
            }
        }
        if self.tick.first_mut().is_some_and(core::mem::take) {
            256
        } else {
            Self::EMPTY as u32
        }
    }
}

/// The task entry receives this handle from the machine. No constructor is exported.
pub struct Device {
    #[allow(dead_code)]
    pair: bool,
}

#[cfg(any(tt_board_arm, tt_board_ia32))]
#[allow(unsafe_code)]
mod port;
#[cfg(any(tt_board_arm, tt_board_ia32))]
pub use port::{invoke, pass, wait, write, Arena, Machine};

#[cfg(test)]
mod tests {
    #[test]
    fn nesting() {
        let mut p = super::Parents([0; 2]);
        assert!(p.empty() && !p.push(0) && p.push(64) && p.push(32));
        assert!(!p.push(16));
        assert_eq!([p.pop(), p.pop(), p.pop()], [Some(32), Some(64), None]);
        assert!(p.empty());
    }
    use super::*;
    #[test]
    fn rejects_invalid_windows_and_payload_overflow() {
        assert!(!Window::<64, 0>::new(0, 512).frame(0));
        assert!(!Window::<64, 3>::new(0, 512).frame(0));
        assert!(!Window::<0, 8>::new(0, 512).frame(0));
        assert!(!Window::<64, 8>::new(0, 63).frame(0));
        assert!(!Window::<64, 8>::new(usize::MAX - 7, 512).frame(usize::MAX - 7));
        assert!(!Window::<64, 8>::new(0, 512).payload(0, usize::MAX, 2));
    }

    #[test]
    fn geometry() {
        assert_eq!(core::mem::size_of::<Inbox<0, 0>>(), 0);
        let mut both = Inbox::<1, 1>::new();
        both.tick();
        both.tick();
        both.push(255);
        assert_eq!([both.poll(), both.poll(), both.poll()], [255, 256, 257]);
        both.push(0);
        both.push(1);
        both.push(2);
        assert_eq!([both.poll(), both.poll()], [258, 257]);
        let mut timer = Inbox::<0, 1>::new();
        timer.push(1);
        timer.tick();
        assert_eq!(timer.poll(), 256);
        let mut rx = Inbox::<1, 0>::new();
        rx.tick();
        rx.push(0);
        assert_eq!([rx.poll(), rx.poll()], [0, 257]);
        let l = Layout::new([512, 1024, 768]);
        assert_eq!(l.bytes(), 2304 + 3 * GAP);
        let w = l.window::<64, 8>(4096, 1);
        let low = 4096 + 512 + GAP;
        assert!(w.frame(low) && w.frame(low + 960));
        assert!(!w.frame(low - 8) && !w.frame(low + 968) && !w.frame(low + 1));
        assert!(!w.payload(low, low + 56, 8) && w.payload(low, low + 64, 960));
    }
    #[test]
    fn reuse() {
        let mut f = Frames {
            current: 0,
            saved: [64, 0],
        };
        assert!(f.dormant(1) && !f.dormant(0) && !f.dormant(2));
        assert_eq!(f.select(64, 1, |_, _| true), None);
        f.saved[1] = 128;
        assert!(!f.dormant(1));
        assert_eq!(f.select(96, 1, |_, _| true), Some(128));
        assert!(!f.dormant(1));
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
