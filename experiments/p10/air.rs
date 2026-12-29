#![no_std]
#![no_main]
#![forbid(unsafe_code)]

mod app;
#[cfg(feature = "scan")]
mod scan;
#[cfg(not(feature = "scan"))]
use tt_modules::scheduler::{assembly::*, Linked, Multi, RoundRobin};
use tt_modules::services::Service;
use tt_startup::{Action, Config, Context, Device, Policy, Startup, Trap, DEFAULT};

#[cfg(not(feature = "local"))]
struct Alarm;
#[cfg(feature = "local")]
struct ByRange;
#[cfg(feature = "local")]
impl Service for ByRange {
    fn handle(v: u32) -> u32 {
        match v {
            0..=79 => 0,
            _ => 3,
        }
    }
}
#[cfg(not(feature = "local"))]
impl Service for Alarm {
    fn handle(v: u32) -> u32 {
        u32::from(v >= 80) * 3
    }
}
#[cfg(feature = "scan")]
type Scheduler = scan::Scan;
#[cfg(not(feature = "scan"))]
tt_modules::schedule_profile!(Routes { Create => Higher });
#[cfg(not(feature = "scan"))]
type Scheduler = Assembler<Multi<2, 4, true, RoundRobin, Linked<2, 4>, usize, Budget>, Routes>;
#[cfg(feature = "basic")]
type Budget = ();
#[cfg(feature = "basic")]
const SLICE: Budget = ();
#[cfg(all(not(feature = "basic"), not(feature = "scan")))]
type Budget = u16;
#[cfg(all(not(feature = "basic"), not(feature = "scan")))]
const SLICE: Budget = 1;

#[cfg(feature = "pool")]
type Pool = tt_modules::memory::Fixed<8>;
#[cfg(feature = "buddy")]
type Pool = tt_modules::memory::Buddy<1>;

struct Driver {
    ready: Scheduler,
    #[cfg(any(feature = "pool", feature = "buddy"))]
    pool: Pool,
}
impl Config<1> for Driver {
    const TIMER: bool = false;
    const RX: bool = false;
    const STACKS: [usize; 1] = [DEFAULT];
}
impl Startup<1> for Driver {
    type State = Self;
    fn boot() -> Self {
        Self {
            #[cfg(feature = "scan")]
            ready: Scheduler::empty(),
            #[cfg(not(feature = "scan"))]
            ready: Scheduler::new(Multi::with_storage(SLICE, RoundRobin, Linked::default())),
            #[cfg(feature = "pool")]
            pool: Pool::new(4),
            #[cfg(feature = "buddy")]
            pool: Pool::new(8, 4),
        }
    }
    fn main(mut io: Device) -> ! {
        app::sample(|v| io.call(32, v));
        tt_startup::write(b"AIR OK\n");
        loop {
            tt_startup::wait()
        }
    }
}
impl Policy for Driver {
    fn handle(&mut self, ctx: Context, trap: Trap, value: u32) -> Action {
        if !matches!(trap, Trap::Service(32)) {
            return Action::Run(ctx.current, u32::MAX);
        }
        #[cfg(any(feature = "pool", feature = "buddy"))]
        {
            use tt_modules::memory::Book;
            let slot = self.pool.take(8).unwrap();
            assert!(self.pool.put(slot).is_ok());
        }
        #[cfg(feature = "local")]
        let level = ByRange::handle(value);
        #[cfg(not(feature = "local"))]
        let level = Alarm::handle(value);
        let next = app::select(&mut self.ready, level as usize);
        Action::Run(ctx.current, next as u32)
    }
}
tt_startup::install!(crate::Driver);
