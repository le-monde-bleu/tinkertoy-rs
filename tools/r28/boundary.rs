#![forbid(unsafe_code)]
// Compile the production ticket source in a private test module. This lets
// the test set the counter just below exhaustion without a public back door.
mod identity {
    include!("../../src/contracts/tickets.rs");

    #[test]
    fn full_width_exhaustion() {
        let mut owner = Requests::<{ u32::MAX }>::new().unwrap();
        owner.serial = u32::MAX - 1;
        let last = owner.begin().unwrap();
        assert_eq!(last.serial.get(), u32::MAX);
        assert!(owner.accept(last));
        assert!(owner.begin().is_none());
        assert!(!owner.cancel());
        assert_eq!(owner.serial, u32::MAX);
    }

    #[test]
    fn zero_capacity() {
        let mut empty = Requests::<0>::new().unwrap();
        assert!(empty.begin().is_none());
        assert!(!empty.cancel());
    }

    #[test]
    fn foreign_stale_duplicate() {
        let mut a = Requests::<2>::new().unwrap();
        let mut b = Requests::<2>::new().unwrap();
        let stale = a.begin().unwrap();
        let foreign = b.begin().unwrap();
        assert!(!a.accept(foreign));
        assert!(a.cancel());
        let current = a.begin().unwrap();
        assert!(!a.accept(stale));
        assert!(a.accept(current));
        assert!(!a.accept(current));
        assert!(a.begin().is_none());
        assert!(b.accept(foreign));
    }
}
