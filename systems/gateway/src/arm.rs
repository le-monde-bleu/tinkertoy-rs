//! Gateway-only port. No fallback event applications.
#[path = "../../../platforms/arm/board/machine.rs"]
#[allow(dead_code)]
mod machine;
use machine::{frame, output, stack_tops};
use tinkertoy_rs::{runtime::*, task::*};
const MONITOR: u8 = 0;
const ACTUATOR: u8 = 1;
const ROLE: u8 = 2;
const GATEWAY: u8 = 2;
const COUNT: usize = 4;
const STACK: usize = 1024;
const STRIDE: usize = STACK + tinkertoy_rs::heap::HEADER;
type State = Gateway;
pub(super) fn init() -> (State, usize) {
    let g = make_gateway();
    let sp = g.0.current_sp();
    (g, sp)
}
pub(super) fn sibling(_: &State, _: usize) -> usize {
    unreachable!()
}
extern "C" fn idle() -> ! {
    loop {
        machine::wait()
    }
}
extern "C" fn exit() -> ! {
    machine::halt()
}
#[forbid(unsafe_code)]
extern "C" fn translator() -> ! {
    use tinkertoy_rs::app::Gateway as _;
    let mut input = [0; 32];
    let mut output = [0; 64];
    loop {
        if machine::service(3, [input.as_mut_ptr() as usize, 32, 0]) == 32 {
            if let Some(n) =
                application::App::handle(&input, &mut output).filter(|n| *n <= output.len())
            {
                machine::service(4, [output.as_ptr() as usize, n, 0]);
            }
        }
    }
}
pub(crate) fn make_gateway() -> Gateway {
    let tops = stack_tops();
    let threads = core::array::from_fn(|id| {
        let top = tops[id];
        let build = Chain(
            |mut t: Thread| {
                t.stack.save(top);
                Ok::<_, ()>(t)
            },
            |mut t: Thread| {
                t.stack.save(frame(
                    t.stack.sp(),
                    if id == 0 {
                        idle as usize
                    } else {
                        translator as usize
                    },
                ));
                Ok(t)
            },
        );
        build
            .init(Task {
                stack: Dedicated::default(),
                properties: (),
                io: Receive::default(),
            })
            .unwrap()
    });
    Gateway(Workers::new(threads))
}
pub(crate) struct Gateway(pub(crate) Workers);
impl Mapper<Frame> for Gateway {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let w = &mut self.0;
        let id = w.current();
        let sp = f as *mut Frame as usize;
        machine::require(machine::frame_valid(id, sp));
        w.save_current(sp);
        match r {
            Request::Service(3) => {
                let addr = f.args[1] as usize;
                let n = f.args[2] as usize;
                if machine::payload(id, sp, addr, n) && w.block(addr, n).is_some() {
                    // The result is committed only when the last byte arrives.
                    f.reply(0);
                } else {
                    f.reply(u32::MAX)
                }
            }
            Request::Receive => {}
            _ => output(r, f),
        }
        // Drain only while a receiver owns a buffer. Mask RX until a thread blocks.
        while let Some(receiver) = w.receiver() {
            if !machine::rx_ready() {
                break;
            }
            machine::drain(receiver, id, f);
        }
        machine::arm_rx(w.pending());
        w.current_sp()
    }
}
const THERMAL: u8 = 15;
