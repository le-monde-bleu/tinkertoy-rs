use tt_modules::services::full::*;
#[derive(Default)]
pub struct Store(Channel<2, 1>);
impl Store {
    pub fn attach<'a, Q: Notices<'a>>(
        &'a self,
    ) -> Option<Full<'a, 2, 1, { u32::MAX }, Separate, Q>> {
        Full::attach(&self.0)
    }
    pub fn lend(&self, i: usize, k: u32) -> Option<Loan<'_, 1>> {
        self.0.lend(i, k)
    }
}
