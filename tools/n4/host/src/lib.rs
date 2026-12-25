#![forbid(unsafe_code)]
#![cfg(test)]
#![allow(unexpected_cfgs)]
#[path = "../../../../systems/lifecycle/src/app.rs"]
mod app;
#[path = "../../../../systems/common/assembly.rs"]
mod assembly;
const SLOT: usize = 1024;
fn base(id: usize) -> usize {
    0x10000 + SLOT * id
}
fn frame(top: usize, _: usize) -> usize {
    top - 64
}
fn service(_: u32, _: [usize; 3]) -> u32 {
    unreachable!()
}
fn emit(_: &[u8]) {
    unreachable!()
}
fn idle() -> ! {
    unreachable!()
}

// Observe the actual guarded allocator, with the same Book interface.
mod probe {
    pub use guards::CheckedReady;
    use tinkertoy_rs::memory::{Block, Book};
    thread_local! {pub static LOG: std::cell::RefCell<Vec<String>>=Default::default();}
    pub fn log(s: String) {
        LOG.with(|v| v.borrow_mut().push(s))
    }
    pub struct CheckedBook<B, const N: usize>(guards::CheckedBook<B, N>);
    impl<B: Book, const N: usize> CheckedBook<B, N> {
        pub fn new(b: B, size: usize, align: usize) -> Self {
            Self(guards::CheckedBook::new(b, size, align))
        }
    }
    impl<B: Book, const N: usize> Book for CheckedBook<B, N> {
        fn take(&mut self, n: usize) -> Option<Block> {
            let b = self.0.take(n)?;
            log(format!("take:{}", b.offset() / super::SLOT));
            Some(b)
        }
        fn put(&mut self, b: Block) -> Result<(), Block> {
            let id = b.offset() / super::SLOT;
            self.0.put(b)?;
            log(format!("released:{id}"));
            Ok(())
        }
    }
}
