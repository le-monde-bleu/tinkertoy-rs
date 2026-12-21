#[path = "../tools/route_a/sampler.rs"]
mod sampler;
use sampler::*;
use std::collections::{HashSet, VecDeque};

// Two owners and a retained last packet per source. A delivered packet may be
// replayed. The oracle names each operation by its globally unique issue step.
fn shared<R: Rule>(label: &str) -> usize {
    const N: usize = if cfg!(debug_assertions) { 4 } else { 8 };
    let count = 8usize.pow(N as u32);
    let mut bad = 0;
    let mut shortest = String::new();
    for mut word in 0..count {
        let mut rules = [R::default(), R::default()];
        let mut live = [None, None];
        let mut packets = [None, None];
        let mut path = [0u8; N];
        for step in 0..N {
            let op = word % 8;
            word /= 8;
            path[step] = b"ABab01XY"[op];
            let dst = op % 2;
            match op {
                0 | 1 if live[dst].is_none() => {
                    packets[dst] = Some((step, rules[dst].begin().unwrap()));
                    live[dst] = Some(step);
                }
                2 | 3 => {
                    live[dst] = None;
                    rules[dst].cancel();
                }
                4..=7 => {
                    let src = if op < 6 { dst } else { 1 - dst };
                    let Some((id, key)) = packets[src] else {
                        continue;
                    };
                    let expected = live[dst] == Some(id);
                    let got = live[dst].is_some() && rules[dst].accept(key);
                    if expected != got {
                        bad += 1;
                        if shortest.is_empty() || step + 1 < shortest.len() {
                            shortest = String::from_utf8(path[..=step].to_vec()).unwrap();
                        }
                        break;
                    }
                    if expected {
                        live[dst] = None;
                    }
                }
                _ => {}
            }
        }
    }
    println!("PAIR,{label},{count},{bad},{shortest}");
    bad
}

#[test]
fn shared_channel() {
    assert!(shared::<Local>("local") > 0);
    assert_eq!(shared::<Tagged>("request"), 0);
}
use tinkertoy_rs::{
    events::RegisterError,
    identity::{EventOwner, Requests},
    kernel::{Cooperative, Fifo, Highest, Preempt},
    runtime::Id,
};

#[test]
fn owners() {
    let mut a = EventOwner::<Fifo, Cooperative>::new([100, 101, 102, 103]);
    let mut b = EventOwner::<Fifo, Cooperative>::new([100, 101, 102, 103]);
    assert_eq!(a.post(Id(1), 800), Ok(Some(101)));
    assert_eq!(a.post(Id(2), 700), Ok(None));
    b.unregister(Id(2)).unwrap();
    assert_eq!(a.unregister(Id(2)), Err(RegisterError::Busy));
    a.register(Id(2), 105).unwrap();
    assert_eq!(a.complete(), Some((800, Some(105))));
    assert_eq!(a.complete(), Some((800, None)));
    a.unregister(Id(2)).unwrap();
    assert_eq!(a.post(Id(2), 800), Err(Id(2)));
    let mut s = EventOwner::<Highest, Preempt>::new([100, 101, 102, 103]);
    s.post(Id(1), 800).unwrap();
    assert_eq!(s.post(Id(3), 700), Ok(Some(103)));
    assert_eq!(s.unregister(Id(1)), Err(RegisterError::Busy));
    assert_eq!(s.complete(), Some((700, None)));
    assert_eq!(s.complete(), Some((800, None)));
}
#[test]
fn domains_replay_and_exhaustion() {
    let mut a = Requests::<3>::new().unwrap();
    let mut b = Requests::<3>::new().unwrap();
    let first = a.begin().unwrap();
    let other = b.begin().unwrap();
    assert!(!a.accept(other) && !b.accept(first));
    assert!(b.accept(other) && !b.accept(other));
    assert!(a.begin().is_none() && a.cancel());
    let second = a.begin().unwrap();
    assert!(!a.accept(first) && a.accept(second));
    assert!(!a.cancel());
    let last = a.begin().unwrap();
    assert!(a.accept(last) && a.begin().is_none() && !a.accept(first));
    let mut rebuilt = Requests::<3>::new().unwrap();
    let fresh = rebuilt.begin().unwrap();
    assert!(!rebuilt.accept(first) && rebuilt.accept(fresh));
}

// Oracle uses unique logical read names. The implementation sees only the payload
// and its own rule's key. All cancellation strategies owe the same delivery semantics.
#[derive(Default, Clone, Debug, Hash, PartialEq, Eq)]
struct Model {
    next: u8,
    live: Option<u8>,
    due: u8,
    ready: VecDeque<u8>,
    sample: Option<u8>,
}
impl Model {
    fn step(&mut self, op: u8, delay: u8, drain: bool) -> u8 {
        match op {
            b'S' if self.live.is_none() && self.due == 0 => {
                self.next += 1;
                self.live = Some(self.next);
                self.due = delay;
                1
            }
            b'T' if self.due > 0 => {
                self.due -= 1;
                if self.due != 0 {
                    return 0;
                }
                if self.ready.len() == 2 {
                    self.live = None;
                    return 0;
                }
                self.ready.push_back(self.next);
                1
            }
            b'C' | b'R' => {
                self.live = None;
                if op == b'R' {
                    self.sample = None
                }
                if drain {
                    let wait = if delay == 1 { 0 } else { self.due };
                    self.ready.clear();
                    self.due = 0;
                    wait
                } else {
                    0
                }
            }
            b'D' => {
                let Some(n) = self.ready.pop_front() else {
                    return 0;
                };
                if self.live != Some(n) {
                    return 0;
                }
                self.sample = self.live.take();
                1
            }
            _ => 0,
        }
    }
    fn state(&self) -> (usize, Option<u8>) {
        (usize::from(self.live.is_none()), self.sample)
    }
}
fn run<R: Rule, Q: Queue<Packet<R::Key>>, S: Source<Packet<R::Key>>>(
    path: &[u8],
    delay: u8,
) -> Option<String> {
    let mut m = Model::default();
    let mut s = Sampler::<R, Q, S>::new();
    for (i, &op) in path.iter().enumerate() {
        let got = match op {
            b'S' => s.start(m.next + 1) as u8,
            b'T' => s.tick() as u8,
            b'C' => s.cancel(),
            b'R' => s.restart(),
            b'D' => s.deliver() as u8,
            _ => unreachable!(),
        };
        let want = m.step(op, delay, R::DRAIN);
        if (got, s.state()) != (want, m.state()) {
            return Some(String::from_utf8(path[..=i].to_vec()).unwrap());
        }
    }
    None
}
fn explore<R: Rule, Q: Queue<Packet<R::Key>>, S: Source<Packet<R::Key>>>(
    name: &str,
    queue: &str,
    source: &str,
    delay: u8,
) {
    // Exhaust every word, including different histories ending at the same logical state.
    let mut states = HashSet::new();
    let mut first = None;
    let mut bad = 0;
    const DEPTH: usize = if cfg!(debug_assertions) { 5 } else { 8 };
    let count = 5usize.pow(DEPTH as u32);
    for mut n in 0..count {
        let mut path = [0u8; DEPTH];
        let mut m = Model::default();
        for op in &mut path {
            *op = b"STCRD"[n % 5];
            n /= 5;
            m.step(*op, delay, R::DRAIN);
        }
        states.insert(m);
        if let Some(err) = run::<R, Q, S>(&path, delay) {
            bad += 1;
            if first
                .as_ref()
                .map_or(true, |s: &String| s.len() > err.len())
            {
                first = Some(err)
            }
        }
    }
    println!(
        "ROW,{name},{queue},{source},{count},{},{bad},{}",
        states.len(),
        first.as_deref().unwrap_or("-")
    );
    let safe = matches!(name, "local" | "request" | "drain");
    assert_eq!(bad == 0, safe || DEPTH < delay as usize + 4);
    for (word, expected_failure) in [
        ("CT", false),
        ("D", false),
        ("CS", false),
        ("CSD", matches!(name, "slot" | "task")),
        ("RSD", name == "slot"),
        ("DSD", false),
    ] {
        let path = format!("S{}{word}", "T".repeat(delay as usize));
        assert_eq!(
            run::<R, Q, S>(path.as_bytes(), delay).is_some(),
            expected_failure,
            "{name} {path}"
        );
    }
    let t = "T".repeat(delay as usize);
    for path in [
        format!("S{t}CS{t}CS{t}DDDS{t}D"),
        format!("S{t}DS{t}DS{t}D"),
        format!("S{t}CS{t}DD"),
    ] {
        if safe {
            assert_eq!(run::<R, Q, S>(path.as_bytes(), delay), None, "{path}");
        }
    }
}
#[test]
fn matrix() {
    macro_rules! trial {
        ($r:ty,$name:literal) => {{
            type P = Packet<<$r as Rule>::Key>;
            explore::<$r, Shift<P>, Timer<P>>($name, "shift", "timer", 1);
            explore::<$r, Ring<P>, Timer<P>>($name, "ring", "timer", 1);
            explore::<$r, Shift<P>, Device<P>>($name, "shift", "device", 3);
            explore::<$r, Ring<P>, Device<P>>($name, "ring", "device", 3);
        }};
    }
    trial!(Slot, "slot");
    trial!(Generation, "task");
    trial!(Local, "local");
    trial!(Tagged, "request");
    trial!(Drain, "drain");
}

#[test]
fn cross_channel_and_backpressure() {
    let (mut a, mut b) = (Local::default(), Local::default());
    let x = a.begin().unwrap();
    b.begin().unwrap();
    assert!(b.accept(x)); // equal local sequence is insufficient on shared channels
    let (mut a, mut b) = (Tagged::<3>::default(), Tagged::<3>::default());
    let x = a.begin().unwrap();
    let y = b.begin().unwrap();
    assert!(!b.accept(x) && b.accept(y));
    type T = Packet<<Tagged as Rule>::Key>;
    let mut tagged = Sampler::<Tagged, Ring<T>, Device<T>>::new();
    let mut drain = Sampler::<Drain, Ring<Packet<()>>, Device<Packet<()>>>::new();
    assert!(tagged.start(17) && drain.start(17));
    assert_eq!((tagged.cancel(), drain.cancel()), (0, 3));
    assert!(drain.start(27));
    for _ in 0..3 {
        assert!(!tagged.start(27));
        tagged.tick();
        drain.tick();
    }
    assert!(tagged.start(27));
    assert!(!tagged.deliver());
    for _ in 0..3 {
        tagged.tick();
    }
    assert!(tagged.deliver() && drain.deliver());
    assert_eq!(tagged.state(), (1, Some(27)));
    assert_eq!(tagged.state(), drain.state());
}
