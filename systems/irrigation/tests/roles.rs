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
    let mut r = Readers::default();
    r.start();
    for id in 1..=3 {
        assert_eq!(r.current(), id);
        r.block();
    }
    for _ in 0..4 {
        assert_eq!(r.current(), 0);
        let mut bytes = 0u8..97;
        r.drain(|| bytes.next());
        assert_eq!(bytes.next(), Some(96));
        for id in 1..=3 {
            assert_eq!(r.current(), id);
            assert_eq!(r.word(id % 3 + 1, 0), None);
            assert_eq!(r.word(id, 8), None);
            for i in 0..8 {
                let first = ((id - 1) * 32 + i * 4) as u8;
                assert_eq!(
                    r.word(id, i as u32).unwrap().to_le_bytes(),
                    [first, first + 1, first + 2, first + 3]
                );
            }
            r.block();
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
    for cut in 0..32 {
        let mut r = Readers::default();
        assert_eq!(r.current(), 0);
        r.drain(|| panic!("no owner before START"));
        r.start();
        r.block();
        // Reader 2 stays active while the first reader is waiting.
        let mut head = core::iter::repeat(0xff).take(cut);
        r.drain(|| head.next());
        assert_eq!(r.current(), 2);
        assert_eq!(r.word(1, 0), None);
        assert_eq!(r.word(2, 0), None);
        let mut tail = core::iter::repeat(0xff).take(32 - cut);
        r.drain(|| tail.next());
        assert_eq!(r.current(), 2);
        r.block();
        assert_eq!(r.current(), 3);
        r.block();
        assert_eq!(r.current(), 1);
        for i in 0..8 {
            assert_eq!(r.word(1, i), Some(u32::MAX));
        }
        assert_eq!(r.word(1, u32::MAX), None);
        r.block();
        r.start();
        assert_eq!(r.current(), 0);
        // Every reader waits again. The old frame must not leak to the next one.
        let mut next = (0..96).map(|i| (i / 32) as u8);
        r.drain(|| next.next());
        for (id, byte) in [(2, 0), (3, 1), (1, 2)] {
            assert_eq!(r.current(), id);
            assert_eq!(r.word(id, 7), Some(u32::from_le_bytes([byte; 4])));
            r.block();
        }
    }
}

#[test]
fn invalid_wait_head_never_consumes_uart() {
    use tt_irrigation::{Controller, SLOTS};
    use tt_modules::scheduler::{assembly::Fifo, Fits, Multi, Ready, RoundRobin};

    struct WrongHead(Option<usize>, usize);
    impl Fits<SLOTS, 1> for WrongHead {}
    impl Ready for WrongHead {
        fn top(&self) -> Option<(usize, usize)> {
            self.0.map(|id| (0, id))
        }
        fn push(&mut self, _: usize, _: usize, _: fn(usize, usize, usize) -> bool) {
            self.0 = Some(self.1);
        }
        fn remove(&mut self, _: usize, _: usize) {
            panic!("no frame was delivered")
        }
    }
    for bad in [0, 2, SLOTS] {
        let run = Multi::<SLOTS, 1, false, _, Fifo<SLOTS>, (), ()>::with_storage(
            (),
            RoundRobin,
            Fifo::default(),
        );
        let mut r = Controller::<[u8; 32], _, _>::new(run, WrongHead(None, bad));
        r.start();
        r.block();
        assert_eq!(r.current(), 2);
        r.drain(|| panic!("idle, running or out of range"));
        assert_eq!(r.word(2, 0), None);
    }
}
