//! Serial IRQ hands a completed command to the consumer. Only the kernel
//! selects the saved stack, never the wire or application.
#![forbid(unsafe_code)]
use super::{call, emit, frame, read_byte};
#[cfg(edge_external)]
use backend::Storage as Slots;
use tinkertoy_rs::interfaces::Pool;
#[cfg(not(edge_external))]
use tinkertoy_rs::modules::Slots;
#[cfg(not(edge_shift))]
use tinkertoy_rs::request::Ring as Queue;
#[cfg(edge_shift)]
use tinkertoy_rs::request::Shift as Queue;

const CLIENTS: usize = if cfg!(edge_dual) { 2 } else { 1 };
#[derive(Default)]
pub struct State {
    bytes: [u8; 4],
    pos: usize,
    inbox: u32,
    armed: u32,
    parent: usize,
    restored: usize,
    pending: bool,
}
fn packet(op: u8, id: u16, v: u8) -> u32 {
    let [a, b] = id.to_le_bytes();
    u32::from_le_bytes([op, a, b, v])
}
impl State {
    fn enter(&mut self, sp: usize) -> usize {
        assert!(self.parent == 0 && self.armed != 0);
        self.parent = sp;
        self.pending = false;
        frame(sp, alarm as usize)
    }
    pub fn receive(&mut self, sp: usize) -> usize {
        while let Some(b) = read_byte() {
            self.bytes[self.pos] = b;
            self.pos += 1;
            if self.pos == 4 {
                self.pos = 0;
                if self.inbox != 0 || self.parent != 0 {
                    continue;
                }
                let cmd = u32::from_le_bytes(self.bytes);
                self.inbox = cmd.max(1);
                if cmd == self.armed && self.armed != 0 {
                    if cfg!(edge_preempt) {
                        return self.enter(sp);
                    }
                    self.pending = true;
                }
            }
        }
        sp
    }
    // SVC 11 is the cooperative handoff after the normal work completes.
    pub fn route_call(
        &mut self,
        sp: usize,
        code: u32,
        a: usize,
        mut reply: impl FnMut(u32),
    ) -> usize {
        let result = match code {
            1 if self.armed == 0 && self.parent == 0 => {
                self.armed = a as u32;
                sp as u32
            }
            2 if self.parent != 0 => {
                self.armed = 0;
                self.restored = core::mem::take(&mut self.parent);
                return self.restored;
            }
            3 => core::mem::take(&mut self.inbox),
            6 => self.parent as u32,
            7 => sp as u32,
            9 => self.armed,
            10 => core::mem::take(&mut self.restored) as u32,
            11 if self.pending => {
                reply(0);
                return self.enter(sp);
            }
            _ => u32::MAX,
        };
        reply(result);
        sp
    }
}
fn send(word: u32) {
    emit(&core::hint::black_box(word.to_le_bytes()));
}
extern "C" fn alarm() -> ! {
    let [_, lo, hi, _] = call(9, 0, 0).to_le_bytes();
    let id = u16::from_le_bytes([lo, hi]);
    send(packet(42, id, 1));
    send(call(6, 0, 0));
    send(call(7, 0, 0));
    send(packet(43, id, 0));
    call(2, 0, 0);
    panic!()
}

pub extern "C" fn run() -> ! {
    let mut buffers = [[0u8; 1]; CLIENTS];
    // Construct the two disjoint lanes directly, without an intermediate array.
    #[cfg(edge_dual)]
    let mut sessions =
        control::WithQueue::<CLIENTS, Queue<tinkertoy_rs::identity::Ticket>>::pair(&mut buffers);
    #[cfg(not(edge_dual))]
    let mut sessions =
        control::WithQueue::<CLIENTS, Queue<tinkertoy_rs::identity::Ticket>>::new(&mut buffers);
    let mut pool = Slots::default();
    let mut waiting = None;
    let mut protected = false;
    // Rolling telemetry window. Begin on delivery, publish only at the
    // end-of-window IRQ. Interrupt mode runs protection before publication.
    let mut window = [0u8; 4];
    let mut cursor = 0;
    let mut sum = 0u16;
    super::start_peer();
    loop {
        let word = call(3, 0, 0);
        if word == 0 {
            continue;
        }
        let [op, lo, hi, v] = word.to_le_bytes();
        let id = u16::from_le_bytes([lo, hi]);
        match op {
            7 if waiting.is_none() => {
                let Some((sample, (slot, hot))) =
                    sessions.try_consume(id, |v| application::stage(&mut pool, v))
                else {
                    send(packet(0xff, id, op));
                    continue;
                };
                sum -= u16::from(window[cursor]);
                window[cursor] = sample;
                cursor = (cursor + 1) % window.len();
                sum += u16::from(sample);
                waiting = Some((id, slot, hot, hot));
                let origin = if hot {
                    call(1, packet(9, id, 0) as usize, 0)
                } else {
                    0
                };
                send(packet(41, id, sample));
                if hot {
                    send(origin)
                } else {
                    send(packet(42, id, 0))
                }
            }
            9 if v == 0 && waiting.is_some_and(|(n, _, _, armed)| n == id && armed) => {
                assert_eq!(sum, window.iter().map(|&x| u16::from(x)).sum::<u16>());
                let average = packet(44, id, (sum / 4) as u8);
                if !cfg!(edge_preempt) {
                    send(average);
                    call(11, 0, 0);
                }
                let resumed = call(10, 0, 0);
                assert!(resumed != 0);
                waiting.as_mut().unwrap().3 = false;
                send(packet(45, id, 0));
                send(resumed);
                send(call(7, 0, 0));
                if cfg!(edge_preempt) {
                    send(average)
                }
            }
            8 if waiting.is_some_and(|(n, _, hot, armed)| n == id && !armed && v == hot as u8) => {
                let (_, slot, hot, _) = waiting.unwrap();
                // No other delivery can advance the window before this ACK.
                if pool.take(slot) != Some(window[(cursor + 3) % 4]) {
                    send(packet(0xff, id, op));
                    continue;
                }
                waiting = None;
                let changed = protected != hot;
                protected = hot;
                send(packet(46, id, protected as u8 | ((changed as u8) << 1)));
            }
            _ => {
                let ok = sessions.command(op, id, v);
                send(packet(if ok { 0x80 | op } else { 0xff }, id, op));
            }
        }
    }
}
