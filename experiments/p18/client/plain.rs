pub fn consume(s: &mut crate::Sink, b: &[u8; 1], ready: bool) -> bool {
    s.accept(b[0], ready)
}
