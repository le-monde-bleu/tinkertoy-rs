type Schedule = urgent::Urgent;
#[path = "../../../systems/common/events.rs"]
mod events;
type Driver = events::State;
const COUNT: usize = 1;
