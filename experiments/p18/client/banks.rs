use tt_modules::services::full::*;
#[derive(Default)]
pub struct Store([Channel<1, 1>; 2]);
impl Store {
    pub fn attach<'a, Q: Notices<'a>>(
        &'a self,
    ) -> Option<Full<'a, 2, 1, { u32::MAX }, Separate, Q>> {
        Some(Full::from_lanes([self.0[0].bind()?, self.0[1].bind()?]))
    }
    pub fn lend(&self, i: usize, k: u32) -> Option<Loan<'_, 1>> {
        self.0.get(i)?.lend(0, k)
    }
}
