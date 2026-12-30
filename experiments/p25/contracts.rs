//! Negative controls for both release and acceptance builds. No kernel linkage.
#![forbid(unsafe_code)]
#[test]
#[should_panic]
fn wrong_alarm_receipt_fails_closed() {
    thermal::report(2, 80, |key| key + 1);
}
#[test]
#[should_panic]
fn missing_receipt_does_not_actuate() {
    let mut n = 0;
    edge::run(
        0,
        |_| 3300,
        |v| {
            n += 1;
            (n, (v + 2).min(125))
        },
        |_, v| (v >= 80, None),
        |_| {},
    );
}
#[test]
fn fan_retains_its_key_on_refusal() {
    let mut fan = edge::Fan::default();
    assert!(!fan.apply(1, true, None));
    assert!(fan.apply(1, true, Some(1)));
    assert!(!fan.apply(1, false, None));
    assert!(fan.on());
}

#[test]
#[cfg_attr(feature = "acceptance", should_panic(expected = "v == _expected"))]
fn other_fifo_data() {
    let mut q = [18, 25].into_iter();
    let result = pipeline::run(&mut q, |_| {}, |q| q.next());
    assert_eq!(result, 43);
}

#[test]
#[cfg_attr(feature = "acceptance", should_panic(expected = "last == i"))]
fn other_worker_result() {
    assert_eq!(lifecycle::run(|i| i + 10), 16);
}

#[test]
#[cfg_attr(feature = "acceptance", should_panic(expected = "_first == 0"))]
fn other_measurement() {
    let mut app = sampler::App::default();
    assert!(app.accept(&4095u16.to_le_bytes()));
    let value = app.retry(|a| a.accept(&[0, 0]), |_| {});
    assert_eq!(value, 0);
}

#[test]
#[cfg_attr(feature = "acceptance", should_panic(expected = "id == _key"))]
fn other_calibration() {
    let mut n = 0;
    let mut log = Vec::new();
    edge::run(
        0,
        |v| v.unwrap_or(3300),
        |v| {
            n += 1;
            (n, v)
        },
        |k, v| thermal::report(k, v, |id| id),
        |s| log.extend_from_slice(s),
    );
    assert_eq!(log, b"EDGE 1 OFF\nEDGE 2 ON\nEDGE 3 OFF\n");
}
