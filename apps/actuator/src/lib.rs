#![no_std]
#![forbid(unsafe_code)]

pub trait ValvePort {
    fn water(&self) -> u32;
    fn set(&mut self, open: bool) -> bool;
    fn alert(&mut self);
    fn acknowledge(&mut self);
    fn empty(&mut self);
}

#[derive(Default)]
pub struct Gate(bool);
impl Gate {
    pub fn set(&mut self, open: bool) -> bool {
        core::mem::replace(&mut self.0, open) != open
    }
}

pub fn open(p: &mut impl ValvePort) {
    if p.water() == 0 {
        p.alert()
    } else {
        p.set(true);
    }
}
pub fn close(p: &mut impl ValvePort) {
    if p.set(false) {
        p.acknowledge()
    }
}
pub fn alert(p: &mut impl ValvePort) {
    p.empty()
}

#[test]
fn gate_reports_only_transitions() {
    let mut gate = Gate::default();
    for (open, changed) in [
        (false, false),
        (true, true),
        (true, false),
        (false, true),
        (false, false),
    ] {
        assert_eq!(gate.set(open), changed);
    }
}
