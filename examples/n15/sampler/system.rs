const COUNT: usize = 1;
#[path = "../../../systems/common/wire.rs"]
mod wire;
use wire::{Link, Storage};
#[path = "../../../systems/common/session.rs"]
mod session;
type Driver = session::State;
impl Policy<COUNT> for Driver {
    const STACKS: [usize; 1] = [DEFAULT];
    const DIRECT: bool = true;
    const TIMER: bool = true;
    const RX: bool = true;
    fn boot() -> Self {
        fn require<P: wire::Compatible<W>, W>() {}
        require::<wire::Peer, wire::Wire>();
        Self::default()
    }
    fn greet(base: u32, send: fn(&[u8])) {
        send(&tinkertoy_rs::wire::message(0, base))
    }
    fn handle(&mut self, c: Context, t: Trap, _: u32) -> Action {
        let mut value = 0;
        match t {
            Trap::Receive => {
                while let Some(b) = (c.read)() {
                    self.byte(b)
                }
            }
            Trap::Tick => self.advance(),
            Trap::Service(19) => value = self.fetch(),
            _ => value = u32::MAX,
        }
        Action::Run(0, value)
    }
    fn main(_: Device) -> ! {
        let mut app = application::App::default();
        let mut pool = Storage::default();
        let mut delivery = tinkertoy_rs::interaction::Delivery::default();
        loop {
            if let Some(bytes) = delivery.poll(|| invoke(19, 0), &mut app, &mut pool) {
                write(&bytes)
            }
            wait()
        }
    }
}
