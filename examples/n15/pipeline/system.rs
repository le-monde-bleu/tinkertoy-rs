#[path = "../../../systems/common/jobs.rs"]
mod jobs;
#[path = "../../../systems/pipeline/src/system.rs"]
mod system;
struct Driver;
const COUNT: usize = 1;
impl Policy<COUNT> for Driver {
    const STACKS: [usize; 1] = [DEFAULT];
    const TIMER: bool = false;
    const RX: bool = false;
    fn boot() -> Self {
        Self
    }
    #[cfg(target_arch = "arm")]
    fn greet(base: u32, send: fn(&[u8])) {
        send(&tinkertoy_rs::wire::message(0, base))
    }
    fn main(_: Device) -> ! {
        write(&[jobs::pipeline()]);
        idle()
    }
}
