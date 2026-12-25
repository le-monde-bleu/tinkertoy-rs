// Test-only N10 adapter. Use the frozen public Controller directly.
use tinkertoy_rs::{
    controller::{Controller, Failure, Properties},
    events::Registry,
    memory::{Allocator, Constant, FreeList},
    modules::{Inbox, Job, Sampler, Slots, Tasks},
    request::Ring,
    runtime::Id,
    schedule_profile,
    scheduler::{
        assembly::{
            Assembler, Block, Create, Fifo, Handler, Higher, Keep, Outcome, Route, Standard,
            Terminate, Tick, Wake, Yield,
        },
        Event, Fits, Multi, Ready, Rules,
    },
    transfer::{Notice, OneShot},
};
struct View {
    running: Option<(usize, usize)>,
}
struct Raw;
type Inner = Multi<2, 4, false, Policy, Storage>;
impl Handler<Inner, Create> for Raw {
    fn run(s: &mut Inner, e: Create) -> Outcome {
        let running = s.current().map(|id| (id, s.level(id).unwrap()));
        match Local::run(&mut View { running }, e)? {
            None => Keep::run(s, e),
            Some(_) => Higher::run(s, e),
        }
    }
}
type Core = Controller<FreeList<2>, Constant<8>, 2, 4, false, Assembler<Inner, Plan>, Tag>;
struct Engine(Core);
impl Engine {
    fn current(&self) -> Option<usize> {
        self.0.current()
    }
    fn create(
        &mut self,
        size: usize,
        p: u8,
        f: impl FnOnce(&mut Tag) -> bool,
    ) -> Result<usize, Failure> {
        self.0
            .create_initialized(size, p, |b, a| f(a).then_some(b.offset()))
    }
    fn exit(&mut self, f: impl FnOnce(Tag)) -> Result<(), Failure> {
        self.0.terminate_with(f)
    }
    fn block(&mut self) -> Result<(), Failure> {
        self.0.block()
    }
    fn wake(&mut self, id: usize) -> Result<(), Failure> {
        self.0.wake(id)
    }
    fn yield_now(&mut self) {
        self.0.yield_now()
    }
    #[cfg(not(feature = "compact"))]
    fn tick(&mut self) {
        self.0.tick()
    }
}
fn fresh() -> Engine {
    Engine(Controller::from_fresh(
        Allocator::new(FreeList::new(128)),
        Inner::fresh(2, Policy, Storage::default()).profile(),
    ))
}
