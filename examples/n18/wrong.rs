//! Negative consumer: an otherwise valid nine-slot system with a one-byte Router.
#![forbid(unsafe_code)]
use tt_dispatch::*;
struct Graph;
impl System for Graph {
    type Map = Self;
    type Hook = Self;
    const TASKS: &'static [Task] = &{
        let mut tasks = [Task {
            entry: Some(worker),
            ready: true,
            priority: 0,
            stack: 512,
        }; 9];
        tasks[0].entry = None;
        tasks
    };
    const TABLE: &'static [Binding] = &[];
    fn init() -> (Self, Self) {
        (Self, Self)
    }
    fn start(_: &mut impl Input) -> ! {
        unreachable!()
    }
}
fn worker(_: &mut dyn Services) -> ! {
    unreachable!()
}
impl Mapper<Context> for Graph {
    type Next = usize;
    fn route(&mut self, _: Request, ctx: &mut Context) -> usize {
        ctx.caller()
    }
}
impl Injector<Graph, usize> for Graph {
    fn inject(&mut self, _: &mut Graph, _: usize, _: &mut usize) {}
}
fn main() {
    let _ = Router::<Graph, 1>::boot();
}
