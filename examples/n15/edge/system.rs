const COUNT: usize = 1;
#[cfg(feature = "external")]
use backend::Storage as Slots;
use tinkertoy_rs::interfaces::Pool;
#[cfg(not(feature = "external"))]
use tinkertoy_rs::modules::Slots;
#[cfg(not(any(feature = "shift", feature = "closed-session")))]
use tinkertoy_rs::request::Ring as Queue;
#[cfg(all(feature = "shift", not(feature = "closed-session")))]
use tinkertoy_rs::request::Shift as Queue;

const CLIENTS: usize = if cfg!(not(feature = "one-client")) {
    2
} else {
    1
};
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
fn call(n: u8, a: usize, _: usize) -> u32 {
    invoke(n + 16, a as u32)
}
type Driver = State;
impl State {
    fn enter(&mut self, sp: usize) -> Action {
        assert!(self.parent == 0 && self.armed != 0);
        self.parent = sp;
        self.pending = false;
        Action::Enter(alarm)
    }
}
impl Policy<COUNT> for State {
    const STACKS: [usize; 1] = [DEFAULT];
    const DIRECT: bool = true;
    const DEPTH: usize = 1;
    const TIMER: bool = false;
    const RX: bool = true;
    fn boot() -> Self {
        Self::default()
    }
    fn greet(base: u32, send: fn(&[u8])) {
        send(&tinkertoy_rs::wire::message(0, base))
    }
    fn main(io: Device) -> ! {
        run(io)
    }
    fn handle(&mut self, c: Context, t: Trap, arg: u32) -> Action {
        let sp = c.sp;
        if t == Trap::Receive {
            while let Some(b) = (c.read)() {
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
                        if cfg!(not(feature = "cooperative")) {
                            return self.enter(sp);
                        }
                        self.pending = true;
                    }
                }
            }

            return Action::Run(0, 0);
        }
        let Trap::Service(16..=255) = t else {
            return Action::Run(0, u32::MAX);
        };
        let Trap::Service(code) = t else {
            unreachable!()
        };
        let result = match code - 16 {
            1 if self.armed == 0 && self.parent == 0 => {
                self.armed = arg;
                sp as u32
            }
            2 if self.parent != 0 => {
                self.armed = 0;
                self.restored = core::mem::take(&mut self.parent);
                return Action::Return(None);
            }
            3 => core::mem::take(&mut self.inbox),
            6 => self.parent as u32,
            7 => sp as u32,
            9 => self.armed,
            10 => core::mem::take(&mut self.restored) as u32,
            11 if self.pending => {
                return self.enter(sp);
            }
            _ => u32::MAX,
        };
        Action::Run(0, result)
    }
}
fn send(word: u32) {
    write(&core::hint::black_box(word.to_le_bytes()));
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
#[cfg(not(feature = "closed-session"))]
fn run(io: Device) -> ! {
    let mut buffers = [[0u8; 1]; CLIENTS];
    // Construct the two disjoint lanes directly, without an intermediate array.
    #[cfg(not(feature = "one-client"))]
    let sessions =
        control::WithQueue::<CLIENTS, Queue<tinkertoy_rs::identity::Ticket>>::pair(&mut buffers);
    #[cfg(feature = "one-client")]
    let sessions =
        control::WithQueue::<CLIENTS, Queue<tinkertoy_rs::identity::Ticket>>::new(&mut buffers);
    serve(io, sessions)
}

#[inline(always)]
fn serve(mut io: Device, mut sessions: impl control::Session) -> ! {
    let mut pool = Slots::default();
    let mut waiting = None;
    let mut protected = false;
    // Rolling telemetry window. Begin on delivery, publish only at the
    // end-of-window IRQ. Interrupt mode runs protection before publication.
    let mut window = [0u8; 4];
    let mut cursor = 0;
    let mut sum = 0u16;

    loop {
        // Keep command acknowledgement, idle poll and resumed SP observation
        // in the same task frame. A nested bulk-write wrapper may still be
        // unwinding when the peer signals the end of the window.
        let word = io.call(19, 0);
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
                if !cfg!(not(feature = "cooperative")) {
                    send(average);
                    io.call(27, 0);
                }
                let resumed = call(10, 0, 0);
                assert!(resumed != 0);
                waiting.as_mut().unwrap().3 = false;
                send(packet(45, id, 0));
                send(resumed);
                send(io.call(23, 0));
                if cfg!(not(feature = "cooperative")) {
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
                let reply = packet(if ok { 0x80 | op } else { 0xff }, id, op);
                for b in reply.to_le_bytes() {
                    tt_startup::Console::send(&mut io, b);
                }
            }
        }
    }
}

#[cfg(all(feature = "closed-session", feature = "shift"))]
compile_error!("closed sessions have no notification queue");

#[cfg(feature = "closed-session")]
fn run(io: Device) -> ! {
    serve(io, control::ClosedSession::<CLIENTS>::default())
}
