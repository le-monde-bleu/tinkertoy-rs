#![no_std]
#![forbid(unsafe_code)]

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Watch {
    ForDry,
    ForWet,
}

pub trait SensorPort {
    fn level(&self) -> u32;
    fn post(&mut self, watch: Watch);
    fn report(&mut self, watch: Watch) -> bool;
    fn watch(&mut self, watch: Watch);
}

fn triggered(watch: Watch, level: u32) -> bool {
    match watch {
        Watch::ForDry => level < 30,
        Watch::ForWet => level > 50,
    }
}

pub fn read(port: &mut impl SensorPort, watch: Watch) {
    if triggered(watch, port.level()) {
        port.post(watch)
    }
}
pub fn notify(port: &mut impl SensorPort, watch: Watch) {
    if port.report(watch) {
        port.watch(match watch {
            Watch::ForDry => Watch::ForWet,
            Watch::ForWet => Watch::ForDry,
        })
    }
}

#[test]
fn strict_thresholds() {
    assert!(triggered(Watch::ForDry, 29));
    assert!(!triggered(Watch::ForDry, 30));
    assert!(!triggered(Watch::ForWet, 50));
    assert!(triggered(Watch::ForWet, 51));
}
