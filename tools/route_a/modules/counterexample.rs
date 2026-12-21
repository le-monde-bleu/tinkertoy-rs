//! Intentional violation of FIFO by a memory-safe downstream implementation.
#![forbid(unsafe_code)]
use tinkertoy_rs::{events::Registry, modules::*, request::Queue, runtime::Id};

#[derive(Default)]
struct Stack(Vec<Job>);
impl Queue<Job> for Stack {
    fn push(&mut self, job: Job) -> bool {
        self.0.push(job);
        true
    }
    fn pop(&mut self) -> Option<Job> {
        self.0.pop()
    }
}
fn main() {
    let mut inbox = Inbox::<Registry<3>, Stack, Slots>::default();
    inbox.bind(Id(1), 1).unwrap();
    inbox.post(Id(1), 10).unwrap();
    inbox.post(Id(1), 20).unwrap();
    let a = inbox.receive().unwrap().1;
    let b = inbox.receive().unwrap().1;
    assert_eq!((a, b), (20, 10));
    println!("10 20 -> {a} {b}");
}
