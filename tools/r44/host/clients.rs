//! The three downstream sources are unchanged. Simulate board I/O and
//! eligibility only. Use the actual pool, placement trait and memory grants.
#![forbid(unsafe_code)]
#![allow(unused_attributes, dead_code)]
extern crate self as tt_foundation;
pub use base::grant;
use core::cell::RefCell;
pub struct Console(RefCell<Vec<u8>>);
impl Console {
    pub fn write(&self, b: &[u8]) {
        self.0.borrow_mut().extend_from_slice(b)
    }
}
pub struct Thread(Vec<u8>);
impl Thread {
    pub fn yield_now(&mut self) {
        self.0.push(b'|')
    }
    pub fn wait_tick(&mut self) -> bool {
        self.0.push(b'*');
        true
    }
    pub fn write(&self, b: &[u8]) {
        TRACE.with(|t| t.borrow_mut().extend_from_slice(b))
    }
}
thread_local! {static TRACE:RefCell<Vec<u8>>=RefCell::new(Vec::new());}
pub struct Ready<'a>(&'a [bool; 2], usize);
#[derive(Clone, Copy)]
pub struct TaskId<'a>(&'a bool, usize);
impl<'a> Ready<'a> {
    pub fn get(&self, i: usize) -> Option<TaskId<'a>> {
        self.0.get(i)?.then(|| TaskId(&self.0[i], i))
    }
}
pub fn rotate(r: Ready<'_>) -> TaskId<'_> {
    r.get(1 - r.1).or_else(|| r.get(r.1)).unwrap()
}
pub enum Program {
    Events(&'static [fn(&Console)]),
    Scheduled([fn(&mut Thread); 2], for<'a> fn(Ready<'a>) -> TaskId<'a>),
}
#[path = "../../../downstream/custom/src/lib.rs"]
mod custom;
#[path = "../../../downstream/dual/src/lib.rs"]
mod dual;
#[path = "../../../downstream/hello/src/lib.rs"]
mod hello;
#[test]
fn console_once() {
    let Program::Events(list) = hello::program() else {
        panic!()
    };
    let c = Console(RefCell::new(vec![]));
    for f in list {
        f(&c)
    }
    assert_eq!(c.0.into_inner(), b"Hello World!\n")
}
#[test]
fn choices() {
    for (program, standard) in [
        (dual::program(), true),
        (custom::program(), cfg!(feature = "standard")),
    ] {
        let Program::Scheduled(_, f) = program else {
            panic!()
        };
        for previous in 0..2 {
            for mask in [[true, true], [false, true], [true, false]] {
                let t = f(Ready(&mask, previous));
                assert!(*t.0 && mask[t.1]);
                assert_eq!(
                    t.1,
                    if standard && mask[1 - previous] {
                        1 - previous
                    } else {
                        usize::from(!mask[0])
                    }
                );
            }
        }
    }
}
#[test]
fn custom_pool_and_tick() {
    let Program::Scheduled([a, b], _) = custom::program() else {
        panic!()
    };
    let mut t = Thread(vec![]);
    a(&mut t);
    b(&mut t);
    assert_eq!(t.0, b"*||");
    let marker = if cfg!(feature = "first") {
        "LOW"
    } else {
        "HIGH"
    };
    TRACE.with(|x| {
        assert_eq!(
            *x.borrow(),
            format!("A1\n{marker}\nTICK\nA2\nB1\nB2\n").as_bytes()
        )
    })
}
