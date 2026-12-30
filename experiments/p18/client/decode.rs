pub fn consume(s: &mut crate::Sink, b: &[u8; 1], ready: bool) -> bool {
    let value = u8::from_le_bytes(*b);
    ready && s.accept(value, true)
}
