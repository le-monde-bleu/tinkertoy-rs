#![forbid(unsafe_code)]
use tt_wire::*;

#[test]
fn split_commands() {
    for cut in 1..8 {
        let mut input = Input::default();
        let bytes = message(MOISTURE, 65);
        let mut head = bytes[..cut].iter().copied();
        let mut tail = bytes[cut..].iter().copied();
        assert_eq!(input.next(|| head.next()), None);
        assert_eq!(input.next(|| tail.next()), Some((MOISTURE, 65)));
    }
}
