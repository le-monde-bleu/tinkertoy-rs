use tt_modules::services::full::{Notices, Request};
pub struct Queue<'a> {
    cells: [Option<Request<'a>>; 2],
    index: usize,
}
impl<'a> Notices<'a> for Queue<'a> {
    fn front(&self) -> Request<'a> {
        self.cells[self.index].unwrap()
    }
    fn offer(r: Request<'a>) -> Option<Self> {
        let index = r.slot();
        let mut cells = [None; 2];
        *cells.get_mut(index)? = Some(r);
        Some(Self { cells, index })
    }
}
