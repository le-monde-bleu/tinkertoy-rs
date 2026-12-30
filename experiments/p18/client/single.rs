pub fn fill(w: &mut impl crate::Put, x: u8) {
    assert!(w.byte(x))
}
