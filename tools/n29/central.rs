//! Single-lane Q+ adapter. The experiment supplies unchanged pool, gate and epoch sources.
type B = [u8; 1];
type Key = (u32, u32);
const N: usize = 1;
include!("base.rs");
include!("gate.rs");
include!("epoch.rs");

pub struct Journal<'a> {
    pool: Pool<'a>,
    loan: Option<Lease<'a>>,
    done: Option<Done<'a>>,
    gate: Gate<Key>,
    key: u16,
    pending: Option<u8>,
}
impl<'a> Journal<'a> {
    pub fn new(buf: &'a mut B) -> Self {
        Self {
            pool: Pool { slots: [Some(buf)], active: [None], owner: domain(), last: 0 },
            loan: None,
            done: None,
            gate: Gate { key: None, seen: false, returned: false },
            key: 0,
            pending: None,
        }
    }
    pub(super) fn reserve(&mut self, key: u16, value: u8) -> Option<()> {
        if self.key != 0 { return None; }
        let w = self.pool.take(0)?;
        self.gate.open((w.key.0, w.key.2));
        self.loan = Some(w);
        self.key = key;
        self.pending = Some(value);
        Some(())
    }
    pub(super) fn step(&mut self, op: u8, id: u16) -> Option<u8> {
        if id == 0 || id != self.key { return None; }
        match op {
            7 => self.loan.as_mut()?.data[0] = self.pending.take()?,
            8 if self.pending.is_none() => self.done = Some(self.loan.take()?.stop()),
            9 if !self.gate.seen => self.gate.notify(self.gate.key?),
            10 => {
                assert!(self.pool.put(self.done.take()?).is_ok());
                self.gate.returned = true;
            }
            11 if self.gate.ready() => {
                self.key = 0;
                self.gate.key = None;
                return Some(self.pool.slots[0].as_deref()?[0]);
            }
            _ => return None,
        }
        Some(0)
    }
}
