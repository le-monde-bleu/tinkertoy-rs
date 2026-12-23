use core::sync::atomic::{AtomicUsize, Ordering};
/// One outstanding operation per owner. The owner must outlive task slot recycling.
/// Tickets can travel through an interrupt queue. They do not authorize raw memory access.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Ticket {
    domain: usize,
    serial: u32,
}

pub struct Requests<const LIMIT: u32 = { u32::MAX }> {
    domain: usize,
    serial: u32,
    pending: bool,
}
impl<const LIMIT: u32> Requests<LIMIT> {
    /// Domain numbers are never recycled within this boot.
    pub fn new() -> Option<Self> {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        let domain = NEXT
            .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |n| n.checked_add(1))
            .ok()?;
        Some(Self {
            domain,
            serial: 0,
            pending: false,
        })
    }
    pub fn begin(&mut self) -> Option<Ticket> {
        if self.pending || self.serial == LIMIT {
            return None;
        }
        self.serial += 1;
        self.pending = true;
        Some(Ticket {
            domain: self.domain,
            serial: self.serial,
        })
    }
    pub fn cancel(&mut self) -> bool {
        core::mem::take(&mut self.pending)
    }
    pub fn accept(&mut self, t: Ticket) -> bool {
        self.pending && t.domain == self.domain && t.serial == self.serial && self.cancel()
    }
}
