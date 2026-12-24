//! Checked stack geometry shared by machine ports. Range checks do not prove
//! exclusivity, initialization or stack liveness. Those belong to the port.
#[derive(Copy, Clone)]
pub struct Stack<const SIZE: usize, const FRAME: usize, const ALIGN: usize> {
    bottom: usize,
}
impl<const S: usize, const F: usize, const A: usize> Stack<S, F, A> {
    #[inline(always)]
    pub const fn new(bottom: usize) -> Self {
        const {
            assert!(F > 0 && F <= S && A.is_power_of_two() && F % A == 0);
        }
        Self { bottom }
    }
    #[inline(always)]
    pub fn frame(self, sp: usize) -> bool {
        sp % A == 0 && self.bottom <= usize::MAX - S && sp.wrapping_sub(self.bottom) <= S - F
    }
    #[inline(always)]
    pub fn payload(self, sp: usize, addr: usize, len: usize) -> bool {
        self.frame(sp)
            && addr >= sp + F
            && addr
                .checked_add(len)
                .is_some_and(|end| end <= self.bottom + S)
    }
}

/// Normalized causes, independent of the machine vector numbers.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Trap {
    Service,
    Clock,
    Receive,
}
impl Trap {
    pub fn arm(vector: u32) -> Option<Self> {
        match vector {
            11 => Some(Self::Service),
            15 => Some(Self::Clock),
            22 => Some(Self::Receive),
            _ => None,
        }
    }
    pub fn ia32(vector: u32) -> Option<Self> {
        match vector {
            255 => Some(Self::Service),
            32 => Some(Self::Clock),
            36 => Some(Self::Receive),
            _ => None,
        }
    }
}

/// Inclusive limits for SP immediately after hardware stacking.
/// A software save grows down by SAVE bytes. Hardware stacking itself
/// needs a separate proof before the task is admitted.
pub fn save_window<const SIZE: usize, const FRAME: usize, const SAVE: usize>(
    base: usize,
) -> Option<[usize; 2]> {
    if SAVE > FRAME || FRAME > SIZE {
        return None;
    }
    Some([
        base.checked_add(SAVE)?,
        base.checked_add(SIZE)?.checked_sub(FRAME - SAVE)?,
    ])
}

#[path = "irq.rs"]
pub mod irq;
