#![forbid(unsafe_code)]
use tt_irrigation::protocol::*;
use tt_irrigation::{Input, Readers};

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

#[test]
fn readers_are_fifo_and_do_not_consume_unowned_bytes() {
    #[path = "../src/gateway/pool.rs"]
    mod pool;
    let mut r = Readers::default();
    r.start();
    for id in 1..=3 {
        assert_eq!(r.current(), id);
        r.block(pool::reserve(r.current()).unwrap());
    }
    for _ in 0..4 {
        assert_eq!(r.current(), 0);
        let mut bytes = 0u8..97;
        r.drain(|| bytes.next());
        assert_eq!(bytes.next(), Some(96));
        for id in 1..=3 {
            assert_eq!(r.current(), id);
            let frame = pool::take(r.current() as u32).unwrap();
            assert_eq!(frame.0, core::array::from_fn(|i| ((id - 1) * 32 + i) as u8));
            assert!(pool::take(id as u32).is_none());
            r.block(pool::reserve(r.current()).unwrap());
        }
    }
}
#[test]
fn gateway_formats_and_rejects() {
    let mut frame = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x80\x00\xff\x03";
    for (method, name) in [(1, "GET"), (2, "POST"), (3, "PUT")] {
        frame[1] = method;
        let mut out = [0; 64];
        let n = demo_gateway::handle(&frame, &mut out).unwrap();
        let mut expected =
            format!("{name} /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n").into_bytes();
        expected.extend_from_slice(&frame[28..]);
        assert_eq!(&out[..n], expected);
    }
    for (offset, b) in [(0, 0), (1, 4), (4, 0x3f), (27, 0)] {
        let mut bad = frame;
        bad[offset] = b;
        assert_eq!(demo_gateway::handle(&bad, &mut [0; 64]), None);
    }
}

#[test]
fn gateway_admits_once_and_keeps_partial_frames_private() {
    #[path = "../src/gateway/pool.rs"]
    mod pool;
    for cut in 0..32 {
        let mut r = Readers::default();
        assert_eq!(r.current(), 0);
        r.drain(|| panic!("no owner before START"));
        r.start();
        r.block(pool::reserve(r.current()).unwrap());
        // Reader 2 stays active while the first reader is waiting.
        let mut head = core::iter::repeat(0xff).take(cut);
        r.drain(|| head.next());
        assert_eq!(r.current(), 2);
        assert!(pool::take(1).is_none());
        assert!(pool::take(2).is_none());
        let mut tail = core::iter::repeat(0xff).take(32 - cut);
        r.drain(|| tail.next());
        assert_eq!(r.current(), 2);
        r.block(pool::reserve(r.current()).unwrap());
        assert_eq!(r.current(), 3);
        r.block(pool::reserve(r.current()).unwrap());
        assert_eq!(r.current(), 1);
        assert_eq!(pool::take(1).unwrap().0, [255; 32]);
        assert!(pool::take(1).is_none());
        r.block(pool::reserve(r.current()).unwrap());
        r.start();
        assert_eq!(r.current(), 0);
        // Every reader waits again. The old frame must not leak to the next one.
        let mut next = (0..96).map(|i| (i / 32) as u8);
        r.drain(|| next.next());
        for (id, byte) in [(2, 0), (3, 1), (1, 2)] {
            assert_eq!(r.current(), id);
            assert_eq!(pool::take(id as u32).unwrap().0, [byte; 32]);
            r.block(pool::reserve(r.current()).unwrap());
        }
        // Return all slots before starting the next independent fixture.
        r.drain(|| Some(0));
        for id in 1..=3 {
            assert_eq!(pool::take(id).unwrap().0, [0; 32]);
        }
    }
}
