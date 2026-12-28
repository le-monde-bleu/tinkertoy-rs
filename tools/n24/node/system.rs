struct Driver;
const COUNT: usize = 1;
impl Policy<COUNT> for Driver {
    const STACKS: [usize; 1] = [DEFAULT];
    const TIMER: bool = false;
    const RX: bool = false;
    fn boot() -> Self {
        Self
    }
    fn main(_: Device) -> ! {
        let (a, b) = relation_client::pair();
        write(&[a, b]);
        idle()
    }
}
