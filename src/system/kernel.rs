//! Fixed-capacity, single-core event scheduler. The running task has its own slot.
use core::marker::PhantomData;

pub trait Priority {
    fn priority(&self) -> u8;
}

/// Return true only if a must precede b. Ties retain arrival order.
pub trait Policy<T> {
    fn before(a: &T, b: &T) -> bool;
}
pub struct Fifo;
impl<T> Policy<T> for Fifo {
    fn before(_: &T, _: &T) -> bool {
        false
    }
}
pub struct Highest;
impl<T: Priority> Policy<T> for Highest {
    fn before(a: &T, b: &T) -> bool {
        a.priority() > b.priority()
    }
}

pub trait OnCreate<T, P: Policy<T>> {
    fn preempt(new: &T, running: &T) -> bool;
}
pub struct Cooperative;
impl<T, P: Policy<T>> OnCreate<T, P> for Cooperative {
    fn preempt(_: &T, _: &T) -> bool {
        false
    }
}
pub struct Preempt;
impl<T, P: Policy<T>> OnCreate<T, P> for Preempt {
    fn preempt(new: &T, running: &T) -> bool {
        P::before(new, running)
    }
}

pub enum Step<T> {
    Done,
    Post { event: T, resume: T },
}
pub trait Dispatch<T> {
    fn handle(&mut self, task: T) -> Step<T>;
}

/// N waiting slots plus one running slot. A full queue returns the rejected event.
///
/// ```compile_fail
/// use tinkertoy_rs::kernel::*;
/// struct Plain;
/// let _ = Kernel::<Plain,Highest,Preempt,4>::new();
/// ```
pub struct Kernel<T, P, H, const N: usize> {
    running: Option<T>,
    ready: [Option<T>; N],
    len: usize,
    components: PhantomData<(P, H)>,
}
impl<T, P: Policy<T>, H: OnCreate<T, P>, const N: usize> Default for Kernel<T, P, H, N> {
    fn default() -> Self {
        Self::new()
    }
}
impl<T, P: Policy<T>, H: OnCreate<T, P>, const N: usize> Kernel<T, P, H, N> {
    pub const fn new() -> Self {
        Self {
            running: None,
            ready: [const { None }; N],
            len: 0,
            components: PhantomData,
        }
    }
    pub fn post(&mut self, mut event: T) -> Result<(), T> {
        let Some(current) = self.running.as_mut() else {
            self.running = Some(event);
            return Ok(());
        };
        if self.len >= N {
            return Err(event);
        }
        if H::preempt(&event, current) {
            core::mem::swap(current, &mut event);
        }
        let mut i = self.len;
        while i > 0 && P::before(&event, self.ready[i - 1].as_ref().unwrap()) {
            self.ready[i] = self.ready[i - 1].take();
            i -= 1;
        }
        self.ready[i] = Some(event);
        self.len += 1;
        Ok(())
    }
    pub fn contains(&self, task: &T) -> bool
    where
        T: PartialEq,
    {
        self.running.as_ref() == Some(task)
            || self.ready[..self.len].iter().flatten().any(|x| x == task)
    }
    pub fn current(&self) -> Option<&T> {
        self.running.as_ref()
    }
    /// Remove the current task on block or termination.
    pub fn leave(&mut self) -> Option<T> {
        let old = self.running.take();
        self.running = self.next();
        old
    }
    fn next(&mut self) -> Option<T> {
        if self.len == 0 {
            return None;
        }
        let first = self.ready[0].take();
        self.len -= 1;
        // Both indices are inside the array by construction. Stop at
        // the active prefix, even for a capacity much larger than len.
        for i in 1..N {
            if i > self.len {
                break;
            }
            self.ready[i - 1] = self.ready[i].take()
        }
        first
    }
    /// Execute one step. On overflow the continuation remains runnable.
    pub fn step(&mut self, dispatcher: &mut impl Dispatch<T>) -> Result<bool, T> {
        let Some(task) = self.running.take() else {
            return Ok(false);
        };
        match dispatcher.handle(task) {
            Step::Done => self.running = self.next(),
            Step::Post { event, resume } => {
                self.running = Some(resume);
                self.post(event)?;
            }
        }
        Ok(true)
    }
    pub fn drain(&mut self, dispatcher: &mut impl Dispatch<T>) -> Result<(), T> {
        while self.step(dispatcher)? {}
        Ok(())
    }
}
