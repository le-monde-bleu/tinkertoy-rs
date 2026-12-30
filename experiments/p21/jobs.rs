#[derive(Default)]
pub struct Ring {
    buf: [u8; 2],
    head: usize,
    len: usize,
}
impl tt_mixed::Jobs for Ring {
    fn push(&mut self, x: u8) -> bool {
        if self.len == 2 {
            return false;
        }
        self.buf[(self.head + self.len) % 2] = x;
        self.len += 1;
        true
    }
    fn pop(&mut self) -> Option<u8> {
        self.len = self.len.checked_sub(1)?;
        let x = self.buf[self.head];
        self.head ^= 1;
        Some(x)
    }
}
