// Three blocked readers and one idle task. Only copy values out of completed slots.
use tinkertoy_rs::{
    app::Gateway,
    runtime::{Thread, Workers},
    task::Dedicated,
};
const COUNT: usize = 4;
struct Driver {
    tasks: Workers,
    data: [[u8; 32]; 3],
}
impl Policy<COUNT> for Driver {
    const DIRECT: bool = true;
    const STACKS: [usize; COUNT] = [DEFAULT; COUNT];
    const TIMER: bool = false;
    const RX: bool = true;
    fn boot() -> Self {
        Self {
            tasks: Workers::new(core::array::from_fn(|_| Thread {
                stack: Dedicated { sp: 0 },
                properties: (),
                io: Default::default(),
            })),
            data: [[0; 32]; 3],
        }
    }
    fn main(_: Device) -> ! {
        invoke(16, 0);
        idle()
    }
    fn worker(_: Device) -> ! {
        let mut input = [0; 32];
        let mut output = [0; 64];
        loop {
            invoke(17, 0);
            for (i, w) in input.chunks_exact_mut(4).enumerate() {
                w.copy_from_slice(&invoke(18, i as u32).to_le_bytes());
            }
            if let Some(n) =
                application::App::handle(&input, &mut output).filter(|n| *n <= output.len())
            {
                write(&output[..n])
            }
        }
    }
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        let id = c.current;
        match t {
            Trap::Service(17) if id != 0 => {
                assert_eq!(id, self.tasks.current());
                assert_eq!(self.tasks.block((id - 1) * 32, 32), Some(id));
            }
            Trap::Service(18) if id != 0 && arg < 8 => {
                assert_eq!(id, self.tasks.current());
                assert_eq!(self.tasks.progress(id), Some(32));
                let i = arg as usize * 4;
                return Action::Run(
                    id,
                    u32::from_le_bytes(self.data[id - 1][i..i + 4].try_into().unwrap()),
                );
            }
            Trap::Service(16) if id == 0 => {}
            Trap::Receive => {}
            _ => return Action::Run(id, u32::MAX),
        }
        while self.tasks.pending() {
            let Some(b) = (c.read)() else { break };
            self.tasks.byte(b, |i, b| self.data[i / 32][i % 32] = b);
        }
        Action::Run(self.tasks.current(), 0)
    }
}
