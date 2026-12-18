//! Thread creation and cleanup services for short-lived threads (paper Fig. 12).
//! Gateway uses the smaller permanent Workers table instead.
use crate::{
    memory::*,
    scheduler::{Event, Multi, State},
    task::*,
};
pub type Dynamic = Task<Recyclable<Block>, Attributes, ()>;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Failure {
    Full,
    NoStack,
    InvalidLevel,
    InvalidEntry,
    NotFound,
    NotRunnable,
}
pub struct Controller<B, A, const N: usize, const L: usize, const PREEMPT: bool> {
    stacks: Allocator<B, A>,
    tasks: [Option<Dynamic>; N],
    schedule: Multi<N, L, PREEMPT>,
}
impl<B: Book, A: Aligner, const N: usize, const L: usize, const PREEMPT: bool>
    Controller<B, A, N, L, PREEMPT>
{
    pub fn new(stacks: Allocator<B, A>, slice: u16) -> Self {
        assert!(N <= 256 && L <= 256);
        Self {
            stacks,
            tasks: [const { None }; N],
            schedule: Multi::new(slice),
        }
    }
    pub fn current(&self) -> Option<usize> {
        self.schedule.current()
    }
    pub fn save_current(&mut self, sp: usize) -> Result<(), Failure> {
        let id = self.current().ok_or(Failure::NotRunnable)?;
        let t = self.tasks[id].as_mut().unwrap();
        let bottom = t.stack.allocation.offset();
        if sp < bottom || sp >= bottom + t.stack.allocation.size() {
            return Err(Failure::InvalidEntry);
        }
        t.stack.sp = sp;
        Ok(())
    }
    pub fn get(&self, id: usize) -> Option<&Dynamic> {
        self.tasks.get(id)?.as_ref()
    }
    /// A frame builder receives the allocated interval and returns an initial
    /// stack offset. No task becomes visible until all steps have succeeded.
    pub fn create(
        &mut self,
        size: usize,
        level: u8,
        build: impl FnOnce(&Block) -> Option<usize>,
    ) -> Result<usize, Failure> {
        if level as usize >= L {
            return Err(Failure::InvalidLevel);
        }
        let id = self
            .tasks
            .iter()
            .position(Option::is_none)
            .ok_or(Failure::Full)?;
        let allocation = self.stacks.allocate(size).ok_or(Failure::NoStack)?;
        let Some(sp) = build(&allocation)
            .filter(|s| *s >= allocation.offset() && *s < allocation.offset() + allocation.size())
        else {
            self.stacks.free(allocation).unwrap();
            return Err(Failure::InvalidEntry);
        };
        let task = Task {
            stack: Recyclable { sp, allocation },
            properties: Attributes {
                id: id as u8,
                priority: level,
                quantum: 0,
            },
            io: (),
        };
        self.tasks[id] = Some(task);
        self.schedule
            .handle(Event::Create(id, level as usize))
            .unwrap();
        Ok(id)
    }
    pub fn create_from<C: Call>(
        &mut self,
        f: &mut C,
        build: impl FnOnce(&Block, u32) -> Option<usize>,
    ) -> Result<usize, Failure> {
        self.create_args::<1>(f, |b, [entry]| build(b, entry))
    }
    /// The call adapter validates access to each argument before allocation.
    pub fn create_args<const K: usize>(
        &mut self,
        f: &mut impl Call,
        build: impl FnOnce(&Block, [u32; K]) -> Option<usize>,
    ) -> Result<usize, Failure> {
        let result = (|| {
            let size = f.argument(1).ok_or(Failure::InvalidEntry)?;
            let level = f
                .argument(2)
                .and_then(|l| u8::try_from(l).ok())
                .ok_or(Failure::InvalidEntry)?;
            let mut args = [0; K];
            for (i, arg) in args.iter_mut().enumerate() {
                *arg = f.argument(i + 3).ok_or(Failure::InvalidEntry)?;
            }
            self.create(size as usize, level, |b| build(b, args))
        })();
        f.reply(result.map_or(u32::MAX, |id| id as u32));
        result
    }
    pub fn kill(&mut self, id: usize) -> Result<(), Failure> {
        self.schedule
            .handle(if self.current() == Some(id) {
                Event::Terminate
            } else {
                Event::Kill(id)
            })
            .map_err(|_| Failure::NotFound)?;
        let t = self.tasks[id].take().unwrap();
        t.retire(
            |_| {},
            |_| {},
            |s: Recyclable<Block>| self.stacks.free(s.allocation).unwrap(),
        );
        Ok(())
    }
    pub fn state(&self, id: usize) -> Option<State> {
        self.schedule.state(id)
    }
    pub fn block(&mut self) -> Result<(), Failure> {
        self.schedule
            .handle(Event::Block)
            .map_err(|_| Failure::NotRunnable)?;
        Ok(())
    }
    pub fn wake(&mut self, id: usize) -> Result<(), Failure> {
        self.schedule
            .handle(Event::Wake(id))
            .map_err(|_| Failure::NotRunnable)?;
        Ok(())
    }
    pub fn yield_now(&mut self) {
        self.schedule.handle(Event::Yield).unwrap();
    }
    pub fn tick(&mut self) {
        self.schedule.handle(Event::Tick).unwrap();
    }
}
