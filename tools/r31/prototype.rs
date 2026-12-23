//! R31 Edge-only specialization. A private stream per lane, one issuer per boot.
//! No DMA, externally delivered loans, or callbacks during command processing.
#![no_std]
#![forbid(unsafe_code)]
use tt_contracts::transfer::Transport;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Access {
    Free,
    Writable,
    Stopped,
    Returned,
    Ready,
}

struct Lane<'a, Q> {
    data: &'a mut [u8; 1],
    notices: Q,
    id: u16,
    access: Access,
    written: bool,
    notified: bool,
    cancelled: bool,
}

impl<Q: Transport<u16>> Lane<'_, Q> {
    fn event(&mut self, op: u8, v: u8) -> bool {
        use Access::*;
        if self.access == Ready || self.access == Free {
            return false;
        }
        match op {
            2 if self.access == Writable && !self.written && v <= 125 => {
                self.data[0] = v;
                self.written = true;
            }
            3 if self.access == Writable && (self.written || self.cancelled) => {
                self.access = Stopped
            }
            4 if self.access == Stopped => self.access = Returned,
            5 if self.written && !self.notified => {
                // This private FIFO is consumed on the same serialized call.
                if !self.notices.push(self.id) {
                    return false;
                }
                if self.notices.pop() != Some(self.id) {
                    return false;
                }
                self.notified = true;
            }
            6 if !self.cancelled => self.cancelled = true,
            _ => return false,
        }
        // Relinquishing interest cannot relinquish device access.
        if self.access == Returned {
            if self.cancelled {
                self.access = Free
            } else if self.notified {
                self.access = Ready
            }
        }
        true
    }
}

pub struct WithQueue<'a, const N: usize, Q> {
    lanes: [Lane<'a, Q>; N],
    last: u16,
}
impl<'a, const N: usize, Q: Transport<u16>> WithQueue<'a, N, Q> {
    pub fn new(data: &'a mut [[u8; 1]; N]) -> Self {
        let mut it = data.iter_mut();
        Self {
            lanes: core::array::from_fn(|_| Lane {
                data: it.next().unwrap(),
                notices: Q::default(),
                id: 0,
                access: Access::Free,
                written: false,
                notified: false,
                cancelled: false,
            }),
            last: 0,
        }
    }

    pub fn command(&mut self, op: u8, id: u16, v: u8) -> bool {
        if id == 0 {
            return false;
        }
        if op == 1 {
            let Some(l) = self.lanes.get_mut(v as usize) else {
                return false;
            };
            if l.access != Access::Free || self.last.checked_add(1) != Some(id) {
                return false;
            }
            self.last = id;
            l.id = id;
            l.written = false;
            l.notified = false;
            l.cancelled = false;
            l.access = Access::Writable;
            return true;
        }
        self.lanes
            .iter_mut()
            .find(|l| l.id == id)
            .is_some_and(|l| l.event(op, v))
    }

    pub fn try_consume<T>(
        &mut self,
        id: u16,
        stage: impl FnOnce(u8) -> Option<T>,
    ) -> Option<(u8, T)> {
        let lane = self
            .lanes
            .iter_mut()
            .find(|l| l.id == id && l.access == Access::Ready)?;
        let sample = lane.data[0];
        let result = stage(sample)?;
        lane.access = Access::Free;
        Some((sample, result))
    }
}
