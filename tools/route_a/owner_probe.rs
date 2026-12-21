//! Pair an independent parameterized manager with the same schedule and table.
#![cfg_attr(target_os = "none", no_std, no_main)]
#![cfg_attr(not(target_os = "none"), forbid(unsafe_code))]
#![allow(dead_code)]
#[cfg(target_os = "none")]
use core::hint::black_box;
use tinkertoy_rs::{
    events::{RegisterError, Registry},
    identity::EventOwner,
    kernel::*,
    runtime::{Events, Id},
};

struct Central<P, H> {
    table: Registry<4>,
    schedule: Events<P, H>,
}
type ResultWord = Result<Option<usize>, Id>;
trait Api: Sized {
    fn build() -> Self;
    fn post(&mut self, id: Id, sp: usize) -> ResultWord;
    fn finish(&mut self) -> Option<(usize, Option<usize>)>;
    fn change(&mut self, id: Id, entry: usize) -> Result<(), RegisterError>;
    fn remove(&mut self, id: Id) -> Result<(), RegisterError>;
}
const ENTRIES: [usize; 4] = [1, 11, 22, 33];
impl<P: Policy<Id>, H: OnCreate<Id, P>> Api for Central<P, H> {
    fn build() -> Self {
        Self {
            table: Registry::new(ENTRIES),
            schedule: Events::new(),
        }
    }
    fn post(&mut self, id: Id, sp: usize) -> ResultWord {
        let entry = self.table.lookup(id).ok_or(id)?;
        Ok(self.schedule.post(id, sp)?.map(|_| entry))
    }
    fn finish(&mut self) -> Option<(usize, Option<usize>)> {
        let (sp, next) = self.schedule.complete()?;
        Some((sp, next.map(|id| self.table.lookup(id).unwrap())))
    }
    fn change(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.table.register(id, entry)
    }
    fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        self.table.unregister(id, |i| self.schedule.busy(i))
    }
}
impl<P: Policy<Id>, H: OnCreate<Id, P>> Api for EventOwner<P, H> {
    fn build() -> Self {
        Self::new(ENTRIES)
    }
    fn post(&mut self, id: Id, sp: usize) -> ResultWord {
        self.post(id, sp)
    }
    fn finish(&mut self) -> Option<(usize, Option<usize>)> {
        self.complete()
    }
    fn change(&mut self, id: Id, entry: usize) -> Result<(), RegisterError> {
        self.register(id, entry)
    }
    fn remove(&mut self, id: Id) -> Result<(), RegisterError> {
        self.unregister(id)
    }
}
#[derive(Debug, PartialEq)]
enum Observation {
    Post(ResultWord),
    Finish(Option<(usize, Option<usize>)>),
    Edit(Result<(), RegisterError>),
}
fn step<T: Api>(d: &mut T, op: usize, sp: usize) -> Observation {
    match op & 7 {
        0..=2 => Observation::Post(d.post(Id((op + 1) as u8), sp)),
        3 => Observation::Finish(d.finish()),
        4 | 5 => Observation::Edit(d.remove(Id((op - 3) as u8))),
        _ => Observation::Edit(d.change(Id((op - 5) as u8), sp + 1)),
    }
}

#[cfg(not(target_os = "none"))]
fn compare<P: Policy<Id>, H: OnCreate<Id, P>>(name: &str) {
    for word in 0..8usize.pow(6) {
        let mut a = Central::<P, H>::build();
        let mut b = EventOwner::<P, H>::build();
        for i in 0..6 {
            let op = (word >> (3 * i)) & 7;
            assert_eq!(
                step(&mut a, op, 800 - 64 * i),
                step(&mut b, op, 800 - 64 * i),
                "{name} {word} {i}"
            );
        }
        for id in [Id(1), Id(2), Id(3)] {
            assert_eq!(a.schedule.busy(id), b.busy(id));
            assert_eq!(a.table.lookup(id), b.lookup(id));
        }
    }
    println!("{name},262144,1572864,0");
}
#[cfg(not(target_os = "none"))]
fn main() {
    compare::<Fifo, Cooperative>("fifo");
    compare::<Highest, Preempt>("priority");
}

#[cfg(target_os = "none")]
mod image {
    use super::*;
    #[cfg(central)]
    type Manager<P, H> = Central<P, H>;
    #[cfg(not(central))]
    type Manager<P, H> = EventOwner<P, H>;
    #[cfg(priority)]
    type App = Manager<Highest, Preempt>;
    #[cfg(not(priority))]
    type App = Manager<Fifo, Cooperative>;
    #[panic_handler]
    fn panic(_: &core::panic::PanicInfo) -> ! {
        loop {
            core::hint::spin_loop()
        }
    }
    #[no_mangle]
    pub static OBJECT_BYTES: u32 = core::mem::size_of::<App>() as u32;
    #[no_mangle]
    pub extern "C" fn probe(mut word: usize) {
        let mut app = App::build();
        black_box(&OBJECT_BYTES);
        for i in 0..6 {
            black_box(step(&mut app, word & 7, 800 - 64 * i));
            word >>= 3;
        }
    }
}
