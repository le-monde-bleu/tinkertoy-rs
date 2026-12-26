use super::{size, Program, COUNT, CUSTOM, RX, TIMER};
#[cfg(target_arch = "arm")]
pub(super) const DEFAULT: usize = 1024;
#[cfg(target_arch = "x86")]
pub(super) const DEFAULT: usize = 4096;
#[cfg(target_arch = "arm")]
const GAP: usize = tinkertoy_rs::heap::HEADER;
#[cfg(target_arch = "x86")]
const GAP: usize = 0;

// One immutable prefix table drives allocation, initialization and every
// restore. No pointers or permissions originate in the application.
const ENDS: [usize; COUNT] = {
    assert!(COUNT > 0 && COUNT <= 8);
    let mut ends = [0; COUNT];
    let mut i = 0;
    let mut offset = 0;
    while i < COUNT {
        assert!(size(i) >= 512 && size(i) <= 65536 && size(i) % 16 == 0);
        offset += size(i) + GAP;
        ends[i] = offset;
        i += 1;
    }
    ends
};
const BYTES: usize = ENDS[COUNT - 1];
fn offset(id: usize) -> usize {
    if !CUSTOM {
        id * (DEFAULT + GAP)
    } else if id == 0 {
        0
    } else {
        ENDS[id - 1]
    }
}
fn slot(delta: usize) -> usize {
    if !CUSTOM {
        return delta / (DEFAULT + GAP);
    }
    ENDS.iter().position(|&end| delta < end).unwrap_or(COUNT)
}
fn window<const F: usize, const A: usize>(base: usize, id: usize) -> tt_startup::Window<F, A> {
    machine::require(id < COUNT);
    let start = offset(id);
    tt_startup::Window::new(base + start, ENDS[id] - start - GAP)
}
#[allow(dead_code)]
pub(super) fn current() -> usize {
    machine::service(7, [0; 3]) as usize
}
use tinkertoy_rs::task::Request;
use tt_startup::{Console, Event};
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

pub(super) struct Device;
impl Device {
    #[allow(dead_code)] // Only the dispatch entry offers application services.
    pub(super) fn call(&mut self, id: u8, arg: u32) -> u32 {
        if id < 16 {
            return u32::MAX;
        }
        machine::service(id as u32, [arg as usize, 0, 0])
    }
}
impl Console for Device {
    fn fail(&self) -> ! {
        machine::require(false);
        loop {
            core::hint::spin_loop()
        }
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
pub(super) fn pass() {
    if COUNT == 2 {
        machine::require(machine::service(2, [0; 3]) == 0);
    }
}
extern "C" fn run() -> ! {
    #[cfg(target_arch = "x86")]
    machine::ready();
    super::main_task(Device)
}
extern "C" fn worker() -> ! {
    super::other_task(Device)
}

// Callbacks receive only scalar input. No borrowed frame crosses the application boundary.
pub(super) struct State {
    program: Program,
    current: usize,
    frames: [usize; COUNT],
    tick_pending: bool,
    byte: Option<u8>,
    overflow: bool,
}
impl State {
    fn new() -> (Self, usize) {
        // All port tasks are permanent. Each id owns the same payload window
        // used by frame_valid; the leading header-sized gap stays reserved.
        let frames = core::array::from_fn(|id| {
            #[cfg(target_arch = "arm")]
            let top = machine::base(id) + size(id);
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
                program: Program::boot(),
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
        self.route_value(sp, Request::Tick, 0).0
    }
    fn receive(&mut self, sp: usize) -> usize {
        while let Some(b) = machine::read_byte() {
            if self.byte.is_some() {
                self.overflow = true
            } else {
                self.byte = Some(b)
            }
        }
        self.route_value(sp, Request::Receive, 0).0
    }
    fn route_value(&mut self, sp: usize, request: Request, arg: u32) -> (usize, u32) {
        let (next, value) = self.program.dispatch(self.current, request, arg);
        machine::require(next < COUNT);
        if next == self.current {
            return (sp, value);
        }
        let restore = self.frames[next];
        #[cfg(target_arch = "arm")]
        machine::require(machine::frame_valid(next, restore));
        #[cfg(target_arch = "x86")]
        {
            machine::require(machine::valid(next, restore));
        }
        self.frames[self.current] = sp;
        self.current = next;
        (restore, value)
    }
    fn control(&mut self, sp: usize, code: u32, arg: u32) -> (usize, u32) {
        match code {
            7 if CUSTOM => (sp, self.current as u32),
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
            16..=255 | 2 => self.route_value(sp, Request::Service(code as u8), arg),
            _ => (sp, u32::MAX),
        }
    }
}
#[cfg(target_arch = "arm")]
use tinkertoy_rs::task::{Call, Frame, Mapper};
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
                let (next, value) = self.control(sp, n as u32, f.args[1]);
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
            let (next, value) = self.control(sp, r.code, r.a as u32);
            machine::reply(sp, value);
            next
        }
    }
}
