#![forbid(unsafe_code)]
use tinkertoy_rs::wire::{message, ACK, DRY, EMPTY, MOISTURE, WATER, WET};
use tt_actuator as valve;
use tt_api::{Batch, Output, Packets, Sensor, Tasks, Threshold, Valve};
use tt_gateway as gateway;
use tt_lifecycle as life;
use tt_monitor as monitor;

#[derive(Default)]
struct Host {
    level: u32,
    posted: Vec<Threshold>,
    replacement: Option<Threshold>,
    closed_link: bool,
    open: bool,
    alerts: usize,
    frame: Option<[u8; 32]>,
    sent: Vec<u8>,
    spawned: u32,
    wakes: usize,
    blocks: usize,
    batches: usize,
}
impl Output for Host {
    fn send(&mut self, data: &[u8]) -> bool {
        if self.closed_link {
            return false;
        }
        self.sent.extend_from_slice(data);
        true
    }
}
impl Sensor for Host {
    fn moisture(&mut self) -> u32 {
        self.level
    }
    fn post(&mut self, t: Threshold) {
        self.posted.push(t)
    }
    fn replace_reader(&mut self, t: Threshold) {
        self.replacement = Some(t)
    }
}
impl Valve for Host {
    fn water(&mut self) -> u32 {
        self.level
    }
    fn alert(&mut self) {
        self.alerts += 1;
    }
    fn set_open(&mut self, v: bool) -> bool {
        core::mem::replace(&mut self.open, v) != v
    }
}
impl Packets for Host {
    fn receive(&mut self, out: &mut [u8; 32]) -> bool {
        if let Some(frame) = self.frame.take() {
            *out = frame;
            true
        } else {
            false
        }
    }
}
#[test]
fn reader_switches_only_after_delivery() {
    use Threshold::*;
    let mut h = Host::default();
    assert_eq!(monitor::input(WATER, 5), None);
    for (level, t) in [(30, Dry), (29, Dry), (50, Wet), (51, Wet)] {
        h.level = monitor::input(MOISTURE, level).unwrap();
        monitor::sample(&mut h, t);
    }
    assert_eq!(h.posted, [Dry, Wet]);
    h.closed_link = true;
    monitor::notify(&mut h, Dry);
    assert_eq!(h.replacement, None);
    h.closed_link = false;
    monitor::notify(&mut h, Dry);
    assert_eq!(h.replacement, Some(Wet));
    monitor::notify(&mut h, Wet);
    assert_eq!(h.replacement, Some(Dry));
    assert_eq!(h.sent, [message(DRY, 0), message(WET, 0)].concat());
}
#[test]
fn empty_refill_and_duplicate_close() {
    use valve::Input::*;
    assert_eq!(valve::input(MOISTURE, 0), None);
    assert_eq!(valve::input(DRY, 0), Some(Open));
    assert_eq!(valve::input(WET, 0), Some(Close));
    assert_eq!(valve::input(WATER, 1), Some(Level(1)));
    let mut h = Host::default();
    valve::open(&mut h);
    assert_eq!(h.alerts, 1);
    assert!(!h.open);
    valve::alert(&mut h);
    h.level = 1;
    valve::open(&mut h);
    assert!(h.open);
    valve::close(&mut h);
    valve::close(&mut h);
    assert_eq!(h.sent, [message(EMPTY, 0), message(ACK, 0)].concat());
}
#[test]
fn gateway_never_replays_stale_buffer() {
    let mut h = Host::default();
    let mut input = [0; 32];
    let mut output = [0; 64];
    for frame in [
        Some(*b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\xff\0\x80\0"),
        None,
        Some([0; 32]),
    ] {
        h.frame = frame;
        gateway::step(&mut h, &mut input, &mut output);
    }
    assert_eq!(
        h.sent,
        b"POST /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n\xff\0\x80\0"
    );
}
impl Tasks for Host {
    fn spawn_child(&mut self) -> Option<u32> {
        self.spawned += 1;
        Some(1)
    }
    fn wake(&mut self, id: u32) -> bool {
        self.wakes += 1;
        id == 1
    }
    fn block(&mut self) {
        self.blocks += 1;
    }
}
impl Batch for Host {
    fn current(&mut self) -> u32 {
        2
    }
    fn spawn_worker(&mut self) -> Option<u32> {
        self.spawned += 1;
        (self.spawned <= 3).then_some(self.spawned)
    }
    fn handoff(&mut self, i: usize) {
        assert_eq!((i, self.spawned), (self.batches, 4));
    }
    fn finish(&mut self, i: usize) {
        assert_eq!(i, self.batches);
        self.batches += 1;
        self.spawned = 0;
    }
}
#[test]
fn lifecycle_and_batch_callbacks() {
    let mut h = Host::default();
    life::parent(&mut h).unwrap();
    life::child(&mut h).unwrap();
    assert_eq!((h.spawned, h.wakes, h.blocks), (6, 6, 1));
    assert_eq!(
        h.sent,
        [b"parent exit\n".repeat(6), b"start resume ".to_vec()].concat()
    );
    let mut b = Host::default();
    life::batches(&mut b).unwrap();
    life::worker(&mut b).unwrap();
    assert_eq!(b.batches, 8);
    assert_eq!(b.sent, b"2");
}

#[test]
fn lifecycle_stops_when_output_fails() {
    let mut h = Host {
        closed_link: true,
        ..Default::default()
    };
    assert_eq!(life::parent(&mut h), Err(life::Error::Output));
    assert_eq!((h.spawned, h.wakes), (1, 0));
    assert_eq!(life::child(&mut h), Err(life::Error::Output));
    assert_eq!(h.blocks, 0);
}
