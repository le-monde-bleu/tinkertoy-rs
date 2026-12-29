#![no_std]
#![no_main]
#![forbid(unsafe_code)]
use tt_modules::{
    execution::{stacks, start, Suspend, Thread},
    scheduler::{
        assembly::{Block, Handle, Terminate, Tick, Wake},
        Multi,
    },
};
use tt_startup::{invoke, write, Action, Config, Context, Device, Policy, Startup, Trap};

tt_composition::service_ids! {
    enum Op { ArmTick = 20, Status = 21, Block = 22, Wake = 23, Exit = 24, Current = 25 }
}
struct Port(usize);
impl Suspend for Port {
    fn block(&mut self) {
        assert_eq!(invoke(Op::Block as u8, 0), self.0 as u32)
    }
}
fn exit() -> ! {
    invoke(Op::Exit as u8, 0);
    unreachable!()
}

fn primary(p: &mut Port) -> ! {
    let mut guard = [0xabu8; 48];
    core::hint::black_box(&mut guard);
    write(b"P8 MAIN\n");
    assert_eq!(invoke(Op::ArmTick as u8, 0), 0);
    // No yield. Only the hardware timer can start the second thread.
    while invoke(Op::Status as u8, 0) == 0 {
        tt_startup::wait()
    }
    assert_eq!(core::hint::black_box(&guard), &[0xab; 48]);
    write(b"P8 PREEMPT RETURN\n");
    assert_eq!(invoke(Op::Wake as u8, 1), 1);
    write(b"P8 WAKE RETURN\n");
    p.block();
    assert_eq!(invoke(Op::Status as u8, 0), N as u32);
    assert_eq!(core::hint::black_box(&guard), &[0xab; 48]);
    write(b"P8 NINE OK\n");
    loop {
        tt_startup::wait()
    }
}
fn consumer(p: &mut impl Suspend) -> ! {
    let mut guard = [0x5au8; 48];
    core::hint::black_box(&mut guard);
    assert_eq!(tt_smoke::sample(core::hint::black_box(4095)), 3300);
    write(b"P8 THREAD 3300\n");
    p.block();
    assert_eq!(core::hint::black_box(&guard), &[0x5a; 48]);
    write(b"P8 RESUMED\n");
    exit()
}
fn drain(p: &mut Port) -> ! {
    assert_eq!(invoke(Op::Status as u8, 0), p.0 as u32);
    if p.0 == N - 1 {
        invoke(Op::Wake as u8, 0);
        unreachable!()
    }
    exit()
}
type Spec = Thread<fn(&mut Port) -> !>;
const N: usize = 9;
const LEVELS: usize = 2;
const TASKS: [Spec; N] = {
    let mut tasks = [Spec {
        entry: drain,
        stack: 512,
        priority: 0,
        ready: true,
    }; N];
    tasks[0] = Spec {
        entry: primary,
        stack: 768,
        priority: 1,
        ready: true,
    };
    tasks[1] = Spec {
        entry: consumer,
        stack: 640,
        priority: 1,
        ready: true,
    };
    tasks
};
struct Driver {
    scheduler: Multi<N, LEVELS, true>,
    armed: bool,
    progress: usize,
}
impl Config<N> for Driver {
    const RX: bool = false;
    const TIMER: bool = true;
    const STACKS: [usize; N] = stacks::<_, N, LEVELS>(&TASKS);
}
impl Startup<N> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self {
            scheduler: start(&TASKS, Multi::new(1)).unwrap(),
            armed: false,
            progress: 0,
        }
    }
    fn main(_: Device) -> ! {
        (TASKS[0].entry)(&mut Port(0))
    }
    const WORKER: Option<tt_startup::Handler> = Some(worker);
}
extern "C" fn worker() -> ! {
    let id = invoke(Op::Current as u8, 0) as usize;
    (TASKS[id].entry)(&mut Port(id))
}
impl Policy for Driver {
    fn handle(&mut self, c: Context, t: Trap, v: u32) -> Action {
        let id = c.current;
        assert_eq!(self.scheduler.current(), Some(id));
        // Independently derive the expected window within the arena.
        const STARTS: [usize; N] = {
            let mut starts = [0; N];
            let mut i = 1;
            while i < N {
                starts[i] = starts[i - 1] + TASKS[i - 1].stack + tt_startup::GAP;
                i += 1;
            }
            starts
        };
        assert!(c.window_start == STARTS[id]);
        assert!(c.offset < TASKS[id].stack);
        let result = match t {
            Trap::Tick => {
                if self.armed {
                    self.armed = false;
                    assert_eq!(self.scheduler.send(Tick), Ok(Some(1)));
                    self.progress = 1;
                }
                0
            }
            Trap::Receive => u32::MAX,
            Trap::Service(number) => match Op::try_from(number) {
                Ok(Op::Current) => id as u32,
                Ok(Op::ArmTick) if id == 0 && self.progress == 0 => {
                    self.armed = true;
                    0
                }
                Ok(Op::Status) => self.progress as u32,
                Ok(Op::Block)
                    if (id == 1 && self.progress == 1) || (id == 0 && self.progress == 2) =>
                {
                    self.scheduler.send(Block).unwrap();
                    id as u32
                }
                Ok(Op::Wake)
                    if (id == 0 && v == 1 && self.progress == 1)
                        || (id == N - 1 && v == 0 && self.progress == id) =>
                {
                    self.scheduler.send(Wake(v as usize)).unwrap();
                    if id == N - 1 {
                        self.progress = N;
                    }
                    v
                }
                Ok(Op::Exit) if id != 0 && id < N - 1 && self.progress == id => {
                    self.progress += 1;
                    return Action::Retire(self.scheduler.send(Terminate).unwrap().unwrap());
                }
                Ok(Op::ArmTick | Op::Block | Op::Wake | Op::Exit) | Err(()) => u32::MAX,
            },
        };
        Action::Run(self.scheduler.current().unwrap(), result)
    }
}
tt_startup::install!(crate::Driver);
