type Schedule = tinkertoy_rs::runtime::Sensor;
#[path = "../../../systems/common/events.rs"]
mod events;
type Driver = events::State;
const COUNT: usize = 1;
