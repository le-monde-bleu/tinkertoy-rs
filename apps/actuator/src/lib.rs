#![no_std]
#![forbid(unsafe_code)]
use irrigation_protocol::{Actuator, ValvePort};
pub struct App;
impl Actuator for App {
    fn open(p: &mut impl ValvePort) {
        if p.water() == 0 {
            p.alert()
        } else {
            p.set(true);
        }
    }
    fn close(p: &mut impl ValvePort) {
        if p.set(false) {
            p.acknowledge()
        }
    }
    fn alert(p: &mut impl ValvePort) {
        p.empty()
    }
}
