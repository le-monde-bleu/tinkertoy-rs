use tinkertoy_rs::port::Stack;
#[test]
fn arm_frame_header_and_payload() {
    let s = Stack::<1024, 64, 8>::new(0x20000010);
    let base = 0x20000010;
    assert!(s.frame(base) && s.frame(base + 960));
    assert!(!s.frame(base - 8) && !s.frame(base + 4) && !s.frame(base + 968));
    assert!(s.payload(base, base + 64, 960));
    assert!(!s.payload(base, base + 63, 1));
    assert!(!s.payload(base, base + 64, 961));
    assert!(!s.payload(base, base + 1040, 1));
    assert!(!s.payload(base, usize::MAX - 1, 4));
    assert!(s.payload(base + 960, base + 1024, 0));
    assert!(!Stack::<1024, 64, 8>::new(usize::MAX - 63).frame(usize::MAX - 63));
}
#[test]
fn i386_matches_integer_reference() {
    use tinkertoy_rs::task::X86Frame;
    const F: usize = core::mem::size_of::<X86Frame>();
    let s = Stack::<4096, F, 4>::new(4096);
    for sp in 4088..=8200 {
        for addr in [4096, sp + F - 1, sp + F, 8191, 8192, usize::MAX] {
            for len in [0, 1, 12, 32, usize::MAX] {
                assert_eq!(
                    s.payload(sp, addr, len),
                    sp % 4 == 0
                        && sp >= 4096
                        && addr >= sp + F
                        && addr as u128 + len as u128 <= 8192
                );
            }
        }
    }
}
