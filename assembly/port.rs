use application::System as Selected;
use tt_startup::{Console, Event, System};
const TIMER: bool = Selected::TIMER;
const RX: bool = Selected::RX;
const COUNT: usize = if Selected::WORKER.is_some() { 2 } else { 1 };

#[cfg(target_arch = "arm")]
#[path = "../platforms/arm/board/machine.rs"]
#[allow(dead_code, unexpected_cfgs)]
mod machine;
#[cfg(target_arch = "arm")]
const STACK: usize = 1024;
#[cfg(target_arch = "arm")]
const STRIDE: usize = STACK + tinkertoy_rs::heap::HEADER;
#[cfg(target_arch = "arm")]
extern "C" fn exit() -> ! {
    machine::halt()
}

#[cfg(target_arch = "x86")]
#[path = "../platforms/ia32/machine.rs"]
#[allow(dead_code, unexpected_cfgs, unused_imports)]
mod machine;

struct Device;
impl Console for Device {
    fn fail(&self) -> ! {
        machine::require(false);
        loop { core::hint::spin_loop() }
    }
    fn send(&mut self, byte: u8) {
        let bytes = [byte];
        machine::require(machine::service(4, [bytes.as_ptr() as usize, 1, 0]) == 1);
    }
    fn poll(&mut self) -> Option<Event> {
        match machine::service(6, [0; 3]) {
            n @ 0..=255 => Some(Event::Byte(n as u8)),
            256 => Some(Event::Tick),
            258 => Some(Event::Overrun),
            257 => None,
            _ => {
                machine::require(false);
                None
            }
        }
    }
    fn yield_now(&mut self) {
        pass()
    }
}
fn pass() {
    if COUNT == 2 {
        machine::require(machine::service(2, [0; 3]) == 0);
    }
}
extern "C" fn run() -> ! {
    #[cfg(target_arch = "x86")]
    machine::ready();
    Selected::start(Device)
}
extern "C" fn worker() -> ! {
    Selected::WORKER.unwrap()(pass)
}

// No callbacks while an interrupt owns State. Coalesce ticks and report RX overflow.
pub(super) struct State {
    current: usize,
    frames: [usize; COUNT],
    tick_pending: bool,
    byte: Option<u8>,
    overflow: bool,
}
impl State {
    fn new() -> (Self, usize) {
        #[cfg(target_arch = "arm")]
        let tops = machine::stack_tops();
        let frames = core::array::from_fn(|id| {
            #[cfg(target_arch = "arm")]
            let top = tops[id];
            #[cfg(target_arch = "x86")]
            let top = machine::top(id);
            machine::frame(
                top,
                if id == 0 {
                    run as usize
                } else {
                    worker as usize
                },
            )
        });
        (
            Self {
                current: 0,
                frames,
                tick_pending: false,
                byte: None,
                overflow: false,
            },
            frames[0],
        )
    }
    fn tick(&mut self, sp: usize) -> usize {
        self.tick_pending = TIMER;
        sp
    }
    fn receive(&mut self, sp: usize) -> usize {
        while let Some(b) = machine::read_byte() {
            if self.byte.is_some() {
                self.overflow = true
            } else {
                self.byte = Some(b)
            }
        }
        sp
    }
    fn control(&mut self, sp: usize, code: u32) -> (usize, u32) {
        match code {
            2 if COUNT == 2 => {
                self.frames[self.current] = sp;
                self.current ^= 1;
                (self.frames[self.current], 0)
            }
            6 if self.current == 0 => {
                let value = if core::mem::take(&mut self.overflow) {
                    self.byte = None;
                    258
                } else if let Some(b) = self.byte.take() {
                    b as u32
                } else if core::mem::take(&mut self.tick_pending) {
                    256
                } else {
                    257
                };
                (sp, value)
            }
            _ => (sp, u32::MAX),
        }
    }
}
#[cfg(target_arch = "arm")]
use tinkertoy_rs::task::{Call, Frame, Mapper, Request};
#[cfg(target_arch = "arm")]
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        machine::require(machine::frame_valid(self.current, sp));
        let next = match r {
            Request::Tick => self.tick(sp),
            Request::Receive => self.receive(sp),
            Request::Service(4) => {
                machine::output(r, f);
                sp
            }
            Request::Service(n) => {
                let (next, value) = self.control(sp, n as u32);
                f.reply(value);
                next
            }
            _ => sp,
        };
        machine::require(machine::frame_valid(self.current, next));
        next
    }
}
#[cfg(target_arch = "arm")]
pub(super) fn init() -> (State, usize) {
    State::new()
}
#[cfg(target_arch = "arm")]
pub(super) fn sibling(_: &State, _: usize) -> usize {
    machine::halt()
}

#[cfg(target_arch = "x86")]
mod app {
    use super::machine;
    pub(super) use super::{State, COUNT, RX, TIMER};
    impl State {
        pub(super) fn current(&self) -> usize {
            self.current
        }
        pub(super) fn service(&mut self, sp: usize, r: machine::Request) -> usize {
            let (next, value) = self.control(sp, r.code);
            // Only restore a frame in the selected task's permanent stack.
            type Stack = tinkertoy_rs::port::Stack<
                { machine::SIZE },
                { core::mem::size_of::<tinkertoy_rs::task::X86Frame>() },
                4,
            >;
            let stack = Stack::new(machine::top(self.current) - machine::SIZE);
            machine::require(stack.frame(next));
            machine::reply(sp, value);
            next
        }
    }
}
