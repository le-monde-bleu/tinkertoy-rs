#![no_std]
#![forbid(unsafe_code)]
pub mod binding;
#[cfg(test)]
mod checks;
pub trait Put {
    fn byte(&mut self, v: u8) -> bool;
}
impl Put for tt_modules::services::full::Loan<'_, 1> {
    fn byte(&mut self, v: u8) -> bool {
        self.push(v)
    }
}
impl<D> Put for tt_modules::services::pool::Writer<'_, D, 1> {
    fn byte(&mut self, v: u8) -> bool {
        self.push(v)
    }
}
#[derive(Default)]
pub struct Sink {
    pub commits: u8,
    pub last: u8,
}
impl Sink {
    fn accept(&mut self, v: u8, ready: bool) -> bool {
        if !ready {
            return false;
        }
        self.commits += 1;
        self.last = v;
        true
    }
}
