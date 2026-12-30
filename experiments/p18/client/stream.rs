pub fn fill(w: &mut impl crate::Put, x: u8) {
    for byte in x.to_le_bytes() {
        assert!(w.byte(byte))
    }
}
