#![forbid(unsafe_code)]

#[test]
fn direct_service_keys_round_trip_and_reject_gaps() {
    tt_composition::service_ids! { enum Key { Start = 16, Stop = 23, Last = 255 } }
    for n in 0..=255 {
        let key = Key::try_from(n).ok().map(|k| k as u8);
        assert_eq!(key, matches!(n, 16 | 23 | 255).then_some(n));
    }
}
