use std::{
    io::{self, BufRead},
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};
use tinkertoy_rs::{
    controller::{Controller, Fields},
    memory::{Allocator, Book, Buddy, Exact, Fixed},
    scheduler::{
        sparse::{Ordered, Policy, Sparse},
        Multi, Ready, State,
    },
};
type App = Controller<Fixed<64>, Exact, 2, 4, true, Multi<2, 4, true>, (Fields<u32, u32>, State)>;
fn life() {
    let mut c = App::assemble(Allocator::new(Fixed::new(2)), Multi::new(2));
    c.create(64, 1, |b| Some(b.offset())).unwrap();
    for i in 0..6 {
        print!("life{i}");
        let id = c.create(64, 3, |b| Some(b.offset())).unwrap();
        let level = c.get(id).unwrap().properties.0.level;
        let record = |c: &App| {
            let current = c.get(c.current().unwrap()).unwrap().properties.0.id;
            let state = |n| c.get(n).map_or(State::Vacant, |t| t.properties.1) as u8;
            print!(",{current}{level}{}{}", state(0), state(1));
        };
        record(&c);
        c.block().unwrap();
        record(&c);
        c.wake(id).unwrap();
        record(&c);
        c.terminate().unwrap();
        record(&c);
        println!();
    }
}
static FREED: AtomicUsize = AtomicUsize::new(0);
struct Level(Ordered<fn(usize, usize) -> bool>);
impl Drop for Level {
    fn drop(&mut self) {
        FREED.fetch_add(1, Relaxed);
    }
}
impl Policy for Level {
    fn first(&self) -> Option<usize> {
        self.0.first()
    }
    fn push(&mut self, id: usize) {
        self.0.push(id)
    }
    fn remove(&mut self, id: usize) {
        self.0.remove(id)
    }
}
fn main() {
    life();
    let made = std::cell::Cell::new(0);
    let mut q = Sparse::retained(|l| -> Box<dyn Policy> {
        made.set(made.get() + 1);
        Box::new(Level(Ordered::new(if l == 3 {
            |a, b| a > b
        } else {
            |_, _| false
        })))
    });
    for n in 0..2 {
        for (i, l) in [1, 1, 3, 3].into_iter().enumerate() {
            q.push(l, i, |_, _, _| false)
        }
        print!("order{n},");
        while let Some((l, id)) = q.top() {
            print!("{id}");
            q.remove(l, id);
        }
        println!(",{},{}", made.get(), FREED.load(Relaxed));
    }
    drop(q);
    println!("drop,{},{}", made.get(), FREED.load(Relaxed));
    let mut buddy = Buddy::<4>::new(16, 16);
    let mut slots = [const { None }; 16];
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let (id, size) = line.split_once(' ').unwrap();
        let id: usize = id.parse().unwrap();
        let size: usize = size.parse().unwrap();
        if size == 0 {
            if let Some(b) = slots[id].take() {
                buddy.put(b).unwrap()
            }
            println!("free,{id}");
        } else {
            assert!(slots[id].is_none());
            slots[id] = buddy.take(size);
            println!(
                "alloc,{id},{size},{}",
                slots[id].as_ref().map_or(-1, |b| b.offset() as i32)
            );
        }
    }
}
