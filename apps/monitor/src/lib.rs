#![no_std]
#![forbid(unsafe_code)]
use irrigation_protocol::{Monitor, SensorPort, Watch};
pub struct App;
impl Monitor for App {
    fn read(port: &mut impl SensorPort, watch: Watch) {
        if watch.sample(port.level()).is_some() {
            port.post(watch)
        }
    }
    fn notify(port: &mut impl SensorPort, watch: Watch) {
        if port.report(watch) {
            port.watch(match watch {
                Watch::ForDry => Watch::ForWet,
                Watch::ForWet => Watch::ForDry,
            })
        }
    }
}
