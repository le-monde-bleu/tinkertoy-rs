#![no_std]
#![forbid(unsafe_code)]

#[test]
fn bind() {
    use tinkertoy_rs::{
        events::{RegisterError, Registry},
        identity::Domain,
    };
    use tt_interfaces::Id;
    let mut d = Domain::<tt_urgent::Urgent, _>::bind(Registry::new([1, 2, 3, 4]));
    assert_eq!(d.post(Id(1), 100), Ok(Some(2)));
    for id in [Id(2), Id(3)] {
        assert_eq!(d.post(id, 200), Ok(None));
        assert_eq!(d.unregister(id), Err(RegisterError::Busy));
    }
    assert_eq!(d.unregister(Id(1)), Err(RegisterError::Busy));
    assert!(d.post(Id(3), 300).is_err());
    for next in [Some(4), Some(3), None] {
        assert_eq!(d.complete(), Some((100, next)));
    }
    d.unregister(Id(2)).unwrap();
    assert!(d.post(Id(2), 400).is_err());
    let mut a = tinkertoy_rs::identity::Requests::<4>::new().unwrap();
    let t: tt_contracts::identity::Ticket = a.begin().unwrap();
    assert!(a.accept(t));
    assert!(!a.accept(t));
    fn port<T: tinkertoy_rs::app::Sampler>() {}
    port::<demo_sampler::App>();
}
