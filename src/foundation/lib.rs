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
    Scheduled([fn(&mut Thread); 2], Selector),
}

/// A selection is valid only for this call. No address or frame is exposed.
#[derive(Clone, Copy)]
pub struct TaskId<'a>(usize, core::marker::PhantomData<&'a ()>);
impl TaskId<'_> {
    pub fn index(self) -> usize {
        self.0
    }
}
#[derive(Clone, Copy)]
pub struct Ready<'a> {
    previous: usize,
    eligible: [bool; 2],
    scope: core::marker::PhantomData<&'a ()>,
}
impl<'a> Ready<'a> {
    pub fn previous(self) -> usize {
        self.previous
    }
    pub fn get(self, i: usize) -> Option<TaskId<'a>> {
        self.eligible
            .get(i)
            .copied()?
            .then_some(TaskId(i, core::marker::PhantomData))
    }
}
pub type Selector = for<'a> fn(Ready<'a>) -> TaskId<'a>;
pub fn rotate(r: Ready<'_>) -> TaskId<'_> {
    r.get(r.previous() ^ 1)
        .or_else(|| r.get(r.previous()))
        .unwrap()
}

#[cfg(any(test, feature = "lm3s811", feature = "ia32"))]
struct Contexts {
    saved: [Option<usize>; 2],
    running: usize,
}
#[cfg(any(test, feature = "lm3s811", feature = "ia32"))]
impl Contexts {
    fn switch(&mut self, sp: usize, exit: bool, select: Selector) -> Option<usize> {
        let previous = self.running;
        assert!(self.saved[previous].is_none());
        self.saved[previous] = (!exit).then_some(sp);
        let eligible = self.saved.map(|s| s.is_some());
        if eligible == [false, false] {
            return None;
        }
        let next = select(Ready {
            previous,
            eligible,
            scope: core::marker::PhantomData,
        })
        .index();
        // Consume exactly one saved context, including a legal self-resume.
        let frame = self.saved[next].take().expect("invalid target");
        self.running = next;
        Some(frame)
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
        assert_eq!(c.switch(3, false, rotate), Some(2));
        assert_eq!(c.switch(4, false, rotate), Some(3));
        assert_eq!(c.switch(5, true, rotate), Some(4));
        assert_eq!(c.switch(6, false, rotate), Some(6));
        assert_eq!(c.switch(7, true, rotate), None);
    }
    #[test]
    fn single() {
        let mut c = Contexts {
            saved: [None, None],
            running: 0,
        };
        assert_eq!(c.switch(1, true, rotate), None);
    }
}
