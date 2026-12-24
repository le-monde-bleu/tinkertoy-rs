//! Thread creation and cleanup services for short-lived threads (paper Fig. 12).
//! Gateway uses the smaller permanent Workers table instead.
use crate::{
    memory::{Aligner, Allocator, Block as Allocation, Book},
    scheduler::{assembly::*, Multi, State},
    task::*,
};
pub type Dynamic<T = Attributes> = Task<Recyclable<Allocation>, T, ()>;
/// Optional identifier and priority words. Unit fields have no storage.
pub struct Fields<I, L> {
    pub id: I,
    pub level: L,
}
pub trait Field {
    const PRESENT: bool = true;
    fn from_byte(value: u8) -> Self;
}
impl Field for () {
    const PRESENT: bool = false;
    fn from_byte(_: u8) {}
}
impl Field for u32 {
    fn from_byte(v: u8) -> Self {
        v.into()
    }
}
impl Field for u8 {
    fn from_byte(v: u8) -> Self {
        v
    }
}
impl<I: Field, L: Field> Properties for Fields<I, L> {
    const MIRROR: bool = L::PRESENT;
    fn update(&mut self, _: State, p: u8, _: Option<u16>) {
        self.level = L::from_byte(p)
    }
    fn build(id: u8, priority: u8) -> Option<Self> {
        Some(Self {
            id: I::from_byte(id),
            level: L::from_byte(priority),
        })
    }
}
/// A property rejected by its representation must not publish a task.
pub trait Properties: Sized {
    fn build(id: u8, priority: u8) -> Option<Self>;
    const MIRROR: bool = false;
    fn update(&mut self, _state: State, _priority: u8, _remaining: Option<u16>) {}
    fn accepts(_level: u8) -> bool {
        true
    }
}
impl<X: Properties, Y: Properties> Properties for (X, Y) {
    const MIRROR: bool = X::MIRROR || Y::MIRROR;
    fn build(id: u8, p: u8) -> Option<Self> {
        Some((X::build(id, p)?, Y::build(id, p)?))
    }
    fn accepts(l: u8) -> bool {
        X::accepts(l) && Y::accepts(l)
    }
    fn update(&mut self, s: State, p: u8, q: Option<u16>) {
        self.0.update(s, p, q);
        self.1.update(s, p, q)
    }
}
impl Properties for crate::attributes::Packed {
    const MIRROR: bool = true;
    fn build(id: u8, p: u8) -> Option<Self> {
        Self::new(id, p, State::Ready)
    }
    fn accepts(l: u8) -> bool {
        l < 4
    }
    fn update(&mut self, s: State, p: u8, _: Option<u16>) {
        use crate::attributes::{MutableLevel, Status};
        assert!(self.set_level(p));
        self.set_state(s)
    }
}
impl Properties for State {
    const MIRROR: bool = true;
    fn build(_: u8, _: u8) -> Option<Self> {
        Some(State::Ready)
    }
    fn update(&mut self, s: State, _: u8, _: Option<u16>) {
        *self = s
    }
}
impl Properties for Attributes {
    const MIRROR: bool = true;
    fn update(&mut self, _: State, p: u8, q: Option<u16>) {
        self.priority = p;
        self.quantum = q.unwrap_or(0)
    }
    fn build(id: u8, priority: u8) -> Option<Self> {
        Some(Self {
            id,
            priority,
            quantum: 0,
        })
    }
}
impl Properties for () {
    fn build(_: u8, _: u8) -> Option<Self> {
        Some(())
    }
}
impl Properties for u8 {
    fn build(id: u8, _: u8) -> Option<Self> {
        Some(id)
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Failure {
    Full,
    NoStack,
    InvalidLevel,
    InvalidEntry,
    NotFound,
    NotRunnable,
}
/// Indices come from the vacant-slot search, never from an unchecked syscall.
struct Slot<const N: usize>(usize);
impl<const N: usize> Slot<N> {
    fn vacant<T>(tasks: &[Option<T>; N]) -> Result<Self, Failure> {
        tasks
            .iter()
            .position(Option::is_none)
            .map(Self)
            .ok_or(Failure::Full)
    }
}
struct Level<const L: usize>(u8);
impl<const L: usize> Level<L> {
    fn checked(n: u8) -> Result<Self, Failure> {
        if (n as usize) < L {
            Ok(Self(n))
        } else {
            Err(Failure::InvalidLevel)
        }
    }
    const fn fixed<const P: u8>() -> Self {
        const {
            assert!((P as usize) < L);
        }
        Self(P)
    }
}
pub type TaskId = crate::stacks::Instance;
pub struct Controller<
    B,
    A,
    const N: usize,
    const L: usize,
    const PREEMPT: bool,
    S = Multi<N, L, PREEMPT>,
    T = Attributes,
> {
    stacks: Allocator<B, A>,
    instances: crate::stacks::Stacks<N>,
    tasks: [Option<Dynamic<T>>; N],
    schedule: S,
}
impl<B: Book, A: Aligner, const N: usize, const L: usize, const PREEMPT: bool>
    Controller<B, A, N, L, PREEMPT>
{
    pub fn new(stacks: Allocator<B, A>, slice: u16) -> Self {
        Self::from_empty(stacks, Multi::new(slice))
    }
}
impl<
        B: Book,
        A: Aligner,
        const N: usize,
        const L: usize,
        const PREEMPT: bool,
        S: Schedule<N, L, PREEMPT>,
        T: Properties,
    > Controller<B, A, N, L, PREEMPT, S, T>
{
    pub fn assemble(stacks: Allocator<B, A>, schedule: S) -> Self {
        assert!(schedule.current().is_none());
        assert!((0..N).all(|i| schedule.state(i) == Some(State::Vacant)));
        Self::from_empty(stacks, schedule)
    }
    pub fn from_fresh(stacks: Allocator<B, A>, fresh: crate::scheduler::Fresh<S>) -> Self {
        Self::from_empty(stacks, fresh.consume())
    }
    fn from_empty(stacks: Allocator<B, A>, schedule: S) -> Self {
        const {
            assert!(N <= 256 && L <= 256);
        }
        Self {
            stacks,
            instances: crate::stacks::Stacks::empty(),
            tasks: [const { None }; N],
            schedule,
        }
    }
    pub fn current(&self) -> Option<usize> {
        self.schedule.current()
    }
    // Only mirrored properties need a scan. The unit configuration folds it away.
    fn refresh(&mut self) {
        if T::MIRROR {
            for (id, t) in self.tasks.iter_mut().enumerate() {
                if let Some(task) = t {
                    task.properties.update(
                        self.schedule.state(id).unwrap(),
                        self.schedule.level(id).unwrap() as u8,
                        self.schedule.remaining(id),
                    )
                }
            }
        }
    }
    pub fn set_priority(&mut self, id: usize, level: u8) -> Result<(), Failure>
    where
        S: Handle<Priority> + Handle<SelfPriority>,
    {
        if self.get(id).is_none() {
            return Err(Failure::NotFound);
        }
        if level as usize >= L || !T::accepts(level) {
            return Err(Failure::InvalidLevel);
        }
        if Some(id) == self.current() {
            self.schedule.send(SelfPriority(level as usize))
        } else {
            self.schedule.send(Priority(id, level as usize))
        }
        .map_err(|_| Failure::NotRunnable)?;
        self.refresh();
        Ok(())
    }
    pub fn instance(&self, id: usize) -> Option<crate::stacks::Instance> {
        self.instances.instance(id)
    }
    /// Convert the legacy policy's immediate slot suggestion at the boundary.
    pub fn candidate(&self) -> Option<TaskId> {
        self.instance(self.current()?)
    }
    pub fn activate(&mut self) -> Option<usize> {
        self.activate_candidate(self.candidate()?)
    }
    pub fn activate_candidate(&mut self, key: TaskId) -> Option<usize> {
        let id = key.task();
        if self.current() != Some(id) || self.state(id) != Some(State::Running) {
            return None;
        }
        let sp = self.get(id)?.stack.sp;
        self.instances.enter(key, sp).then_some(sp)
    }
    pub fn hold_reply(&mut self, id: usize) -> Option<crate::stacks::Writeback> {
        if self.state(id) != Some(State::Blocked) {
            return None;
        }
        self.instances.hold(self.instance(id)?)
    }
    pub fn write_reply(
        &mut self,
        key: &crate::stacks::Writeback,
        store: impl FnOnce(usize),
    ) -> bool {
        let tasks = &self.tasks;
        self.instances
            .complete(key, |id| store(tasks[id].as_ref().unwrap().stack.sp))
    }
    pub fn kill_instance(&mut self, key: crate::stacks::Instance) -> Result<(), Failure>
    where
        S: Handle<Kill> + Handle<Terminate>,
    {
        if !self.instances.valid(key) {
            return Err(Failure::NotFound);
        }
        self.kill(key.task())
    }
    pub fn save_current(&mut self, sp: usize) -> Result<(), Failure> {
        let id = self.current().ok_or(Failure::NotRunnable)?;
        if !self
            .instances
            .detach(self.instance(id).ok_or(Failure::NotFound)?, sp)
        {
            return Err(Failure::InvalidEntry);
        }
        let t = self.tasks[id].as_mut().unwrap();
        let bottom = t.stack.allocation.offset();
        if sp < bottom || sp >= bottom + t.stack.allocation.size() {
            return Err(Failure::InvalidEntry);
        }
        t.stack.sp = sp;
        Ok(())
    }
    pub fn get(&self, id: usize) -> Option<&Dynamic<T>> {
        self.tasks.get(id)?.as_ref()
    }
    /// A frame builder receives the allocated interval and returns an initial
    /// stack offset. No task becomes visible until all steps have succeeded.
    pub fn create(
        &mut self,
        size: usize,
        level: u8,
        build: impl FnOnce(&Allocation) -> Option<usize>,
    ) -> Result<usize, Failure>
    where
        S: Handle<Create>,
    {
        self.create_initialized(size, level, |b, _| build(b))
    }
    /// The initializer may configure optional fields and construct the frame.
    /// A rejected frame drops properties and returns its stack before publication.
    pub fn create_initialized(
        &mut self,
        size: usize,
        level: u8,
        init: impl FnOnce(&Allocation, &mut T) -> Option<usize>,
    ) -> Result<usize, Failure>
    where
        S: Handle<Create>,
    {
        self.publish(size, Level::checked(level)?, init)
    }
    /// Static priority for the boot task. Properties may impose extra limits.
    pub fn create_at<const P: u8>(
        &mut self,
        size: usize,
        build: impl FnOnce(&Allocation) -> Option<usize>,
    ) -> Result<usize, Failure>
    where
        S: Handle<Create>,
    {
        self.publish(size, Level::fixed::<P>(), |b, _| build(b))
    }
    fn publish(
        &mut self,
        size: usize,
        Level(level): Level<L>,
        init: impl FnOnce(&Allocation, &mut T) -> Option<usize>,
    ) -> Result<usize, Failure>
    where
        S: Handle<Create>,
    {
        if !T::accepts(level) {
            return Err(Failure::InvalidLevel);
        }
        let Slot(id) = Slot::vacant(&self.tasks)?;
        let mut properties = T::build(id as u8, level).ok_or(Failure::InvalidEntry)?;
        let allocation = self.stacks.allocate(size).ok_or(Failure::NoStack)?;
        let Some(instance) = self
            .instances
            .bind(id, allocation.offset(), allocation.size())
        else {
            self.stacks.free(allocation).unwrap();
            return Err(Failure::NoStack);
        };
        let Some(sp) = init(&allocation, &mut properties)
            .filter(|s| *s >= allocation.offset() && *s < allocation.offset() + allocation.size())
        else {
            assert!(self.instances.retire(instance));
            self.stacks.free(allocation).unwrap();
            return Err(Failure::InvalidEntry);
        };
        if self.schedule.send(Create(id, level as usize)).is_err() {
            assert!(self.instances.retire(instance));
            self.stacks.free(allocation).unwrap();
            return Err(Failure::NotRunnable);
        }
        self.tasks[id] = Some(Task {
            stack: Recyclable { sp, allocation },
            properties,
            io: (),
        });
        self.refresh();
        Ok(id)
    }
    pub fn create_from<C: Call>(
        &mut self,
        f: &mut C,
        build: impl FnOnce(&Allocation, u32) -> Option<usize>,
    ) -> Result<usize, Failure>
    where
        S: Handle<Create>,
    {
        self.create_args::<1>(f, |b, [entry]| build(b, entry))
    }
    /// The call adapter validates access to each argument before allocation.
    pub fn create_args<const K: usize>(
        &mut self,
        f: &mut impl Call,
        build: impl FnOnce(&Allocation, [u32; K]) -> Option<usize>,
    ) -> Result<usize, Failure>
    where
        S: Handle<Create>,
    {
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
    pub fn kill(&mut self, id: usize) -> Result<(), Failure>
    where
        S: Handle<Kill> + Handle<Terminate>,
    {
        self.kill_with(id, |_| {})
    }
    /// Finish properties after scheduler removal and before stack reuse.
    pub fn kill_with(&mut self, id: usize, finish: impl Finalize<T>) -> Result<(), Failure>
    where
        S: Handle<Kill> + Handle<Terminate>,
    {
        if self.get(id).is_none() {
            return Err(Failure::NotFound);
        }
        if self.current() == Some(id) {
            return self.terminate_with(finish);
        }
        if !self
            .instances
            .ready(self.instance(id).ok_or(Failure::NotFound)?)
        {
            return Err(Failure::NotRunnable);
        }
        self.schedule
            .send(Kill(id))
            .map_err(|_| Failure::NotFound)?;
        self.release(id, finish)
    }
    pub fn terminate(&mut self) -> Result<(), Failure>
    where
        S: Handle<Terminate>,
    {
        self.terminate_with(|_| {})
    }
    /// Finish properties after scheduler removal and before stack reuse.
    pub fn terminate_with(&mut self, finish: impl Finalize<T>) -> Result<(), Failure>
    where
        S: Handle<Terminate>,
    {
        let id = self.current().ok_or(Failure::NotRunnable)?;
        if !self
            .instances
            .ready(self.instance(id).ok_or(Failure::NotFound)?)
        {
            return Err(Failure::NotRunnable);
        }
        self.schedule
            .send(Terminate)
            .map_err(|_| Failure::NotRunnable)?;
        self.release(id, finish)
    }
    fn release(&mut self, id: usize, finish: impl Finalize<T>) -> Result<(), Failure> {
        if self.state(id) != Some(State::Vacant) {
            return Err(Failure::NotRunnable);
        }
        let instance = self.instance(id).ok_or(Failure::NotFound)?;
        let t = self.tasks[id].take().unwrap();
        t.retire(
            |_| {},
            finish,
            |s: Recyclable<Allocation>| {
                assert!(self.instances.retire(instance));
                self.stacks.free(s.allocation).unwrap()
            },
        );
        self.refresh();
        Ok(())
    }
    pub fn state(&self, id: usize) -> Option<State> {
        self.schedule.state(id)
    }
    pub fn block(&mut self) -> Result<(), Failure>
    where
        S: Handle<Block>,
    {
        let id = self.current().ok_or(Failure::NotRunnable)?;
        let key = self.instance(id).ok_or(Failure::NotRunnable)?;
        if !self.instances.ready(key) {
            return Err(Failure::NotRunnable);
        }
        self.schedule
            .send(Block)
            .map_err(|_| Failure::NotRunnable)?;
        assert!(self.instances.suspend(key, true));
        self.refresh();
        Ok(())
    }
    pub fn wake_instance(&mut self, key: crate::stacks::Instance) -> Result<(), Failure>
    where
        S: Handle<Wake>,
    {
        if !self.instances.valid(key) {
            return Err(Failure::NotFound);
        }
        self.wake(key.task())
    }
    pub fn wake(&mut self, id: usize) -> Result<(), Failure>
    where
        S: Handle<Wake>,
    {
        if !self
            .instances
            .ready(self.instance(id).ok_or(Failure::NotRunnable)?)
        {
            return Err(Failure::NotRunnable);
        }
        let key = self.instance(id).ok_or(Failure::NotRunnable)?;
        self.schedule
            .send(Wake(id))
            .map_err(|_| Failure::NotRunnable)?;
        assert!(self.instances.suspend(key, false));
        self.refresh();
        Ok(())
    }
    pub fn yield_now(&mut self)
    where
        S: Handle<Yield>,
    {
        self.schedule.send(Yield).unwrap();
        self.refresh();
    }
    pub fn tick(&mut self)
    where
        S: Handle<Tick>,
    {
        self.schedule.send(Tick).unwrap();
        self.refresh();
    }
}

#[cfg(feature = "alloc")]
mod sparse_controller {
    extern crate alloc;
    use super::*;
    use crate::scheduler::sparse::{Policy, Sparse};
    use alloc::boxed::Box;

    impl<B, A, const N: usize, const L: usize, const P: bool, R, F, D, C, T>
        Controller<B, A, N, L, P, Multi<N, L, P, R, Sparse<F>, D, C>, T>
    where
        F: FnMut(usize) -> Box<dyn Policy>,
    {
        /// Migrate only the ready queue. Never expose mutable scheduling state
        /// independently of the controller's live task table.
        pub fn replace_policy(
            &mut self,
            level: usize,
            policy: Box<dyn Policy>,
        ) -> Result<Box<dyn Policy>, Box<dyn Policy>> {
            self.schedule.replace_policy(level, policy)
        }
    }
}
