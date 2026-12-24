#![no_std]
#![deny(unsafe_op_in_unsafe_fn)]
//! Single-core mechanisms, with privileged board code enabled only by the image builder.
pub mod grant;
pub mod port;
pub mod stacks;

#[cfg(all(feature = "lm3s811", feature = "ia32"))]
compile_error!("choose exactly one board");
#[cfg(any(feature = "lm3s811", feature = "ia32"))]
mod runtime;

pub struct Console {
    _private: (),
}
pub struct Thread {
    _private: core::marker::PhantomData<*mut ()>,
}

/// Static tasks. No caller-supplied stack pointer, vector or return address.
#[derive(Clone, Copy)]
pub enum Program {
    Events(&'static [fn(&Console)]),
    Threads([fn(&mut Thread); 2]),
}

/// Cooperative context selection. A completed slot cannot be resumed.
#[cfg(any(test, feature = "lm3s811", feature = "ia32"))]
struct Contexts {
    saved: [Option<usize>; 2],
    running: usize,
}
#[cfg(any(test, feature = "lm3s811", feature = "ia32"))]
impl Contexts {
    fn switch(&mut self, sp: usize, exit: bool) -> Option<usize> {
        self.saved[self.running] = (!exit).then_some(sp);
        let peer = self.running ^ 1;
        if self.saved[peer].is_some() {
            self.running = peer
        }
        self.saved[self.running].take()
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use port::Stack;
    #[test]
    fn frame_region() {
        let s = Stack::<1024, 64, 8>::new(1024);
        assert!(s.frame(1984) && s.frame(1024));
        assert!(!s.frame(1992) && !s.frame(1025) && !s.frame(1016));
        assert!(!Stack::<1024, 64, 8>::new(usize::MAX - 511).frame(usize::MAX - 511));
    }
    #[test]
    fn payload() {
        let s = Stack::<4096, 44, 4>::new(0);
        assert!(s.payload(0, 44, 4052));
        assert!(!s.payload(0, 43, 1) && !s.payload(0, 44, 4053) && !s.payload(0, usize::MAX, 1));
    }
    #[test]
    fn suspend_exit() {
        let mut c = Contexts {
            saved: [None, Some(2)],
            running: 0,
        };
        assert_eq!(c.switch(3, false), Some(2));
        assert_eq!(c.switch(4, false), Some(3));
        assert_eq!(c.switch(5, true), Some(4));
        assert_eq!(c.switch(6, false), Some(6));
        assert_eq!(c.switch(7, true), None);
    }
    #[test]
    fn single() {
        let mut c = Contexts {
            saved: [None, None],
            running: 0,
        };
        assert_eq!(c.switch(1, true), None);
    }
}
