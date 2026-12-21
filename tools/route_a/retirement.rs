//! Research probe only. Compile directly against the R11 library (see architecture report).
#![forbid(unsafe_code)]
#[allow(dead_code)]
mod sampler;
use sampler::*;

// One-shot, untagged. No synchronous stop. The violation variant repeats the first
// terminal notification after a subsequent submission, ahead of its own result.
struct OneShot<const TICKS: u8, const DUP: bool> {
    active: Option<Packet<()>>,
    remaining: u8,
    late: Option<Packet<()>>,
}
impl<const N: u8, const D: bool> Default for OneShot<N, D> {
    fn default() -> Self {
        Self {
            active: None,
            remaining: 0,
            late: None,
        }
    }
}
impl<const N: u8, const D: bool> Source<Packet<()>> for OneShot<N, D> {
    fn submit(&mut self, x: Packet<()>) {
        assert!(self.active.replace(x).is_none());
        self.remaining = N;
    }
    fn tick(&mut self) -> Option<Packet<()>> {
        self.active?;
        if let Some(old) = self.late.take() {
            return Some(old);
        }
        if N == 0 {
            return None;
        }
        self.remaining -= 1;
        if self.remaining != 0 {
            return None;
        }
        let out = self.active.take();
        if D {
            self.late = out
        }
        out
    }
    fn stop(&mut self) -> u8 {
        panic!("synchronous stop unavailable")
    }
}

type Endpoint<Q, const N: u8, const D: bool> = Sampler<Slot, Q, OneShot<N, D>>;
// Existing Sampler keeps converting set after cancellation. A single owner also
// retires a queued terminal record before admitting another read. No external
// route, reentrant call, unsolicited notification or shared DMA buffer is modeled.
fn trial<Q: Queue<Packet<()>>, const N: u8, const D: bool>(path: &[u8], guard: bool) -> bool {
    let mut s = Endpoint::<Q, N, D>::new();
    // Reference: at most one outstanding physical read. The logical target is
    // its unique issue step, never the caller's slot. Cancel retires the target.
    let mut active = None;
    let mut due = 0;
    let mut ready = None;
    let mut sample = None;
    for (step, &op) in path.iter().enumerate() {
        let name = step as u8 + 1;
        let (got, want) = match op {
            b'S' => {
                let ok = active.is_none() && due == 0;
                if ok {
                    active = Some(name);
                    due = N;
                }
                (s.start(name), ok)
            }
            b'T' => {
                let terminal = due == 1;
                due = due.saturating_sub(1);
                if terminal {
                    ready = active
                }
                let pushed = s.tick();
                if guard && pushed && s.state().0 == 1 {
                    assert!(!s.deliver());
                }
                // Internal queue capacity is not part of the client API.
                (false, false)
            }
            b'C' | b'R' => {
                active = None;
                ready = None;
                if op == b'R' {
                    sample = None;
                    s.restart();
                } else {
                    s.cancel();
                }
                if guard {
                    assert!(!s.deliver());
                }
                (false, false)
            }
            b'D' => {
                let ok = ready.is_some();
                if ok {
                    sample = ready.take();
                    active = None;
                }
                (s.deliver(), ok)
            }
            _ => unreachable!(),
        };
        if got != want || s.state() != (usize::from(active.is_none()), sample) {
            return false;
        }
    }
    true
}

fn explore<Q: Queue<Packet<()>>, const N: u8>(queue: &str) {
    for guard in [false, true] {
        let mut bad = 0;
        let count = 5usize.pow(8);
        for mut i in 0..count {
            let mut path = [0; 8];
            for op in &mut path {
                *op = b"STCRD"[i % 5];
                i /= 5;
            }
            if !trial::<Q, N, false>(&path, guard) {
                bad += 1
            }
        }
        assert_eq!(bad == 0, guard);
        println!("{queue},{N},{guard},{count},{bad}");
    }
}
fn main() {
    println!("queue,ticks,retire,words,divergent");
    explore::<Shift<Packet<()>>, 1>("shift");
    explore::<Ring<Packet<()>>, 1>("ring");
    explore::<Shift<Packet<()>>, 3>("shift");
    explore::<Ring<Packet<()>>, 3>("ring");
    type Q = Ring<Packet<()>>;
    assert!(trial::<Q, 1, false>(b"SCTSTD", true));
    assert!(!trial::<Q, 1, true>(b"SCTSTD", true));
    let mut stuck = Endpoint::<Q, 0, false>::new();
    assert!(stuck.start(1));
    stuck.cancel();
    for _ in 0..1024 {
        assert!(!stuck.tick() && !stuck.start(2));
    }
    eprintln!("repeat detected on SCTSTD; missing terminal blocked 1024 retries");
}
