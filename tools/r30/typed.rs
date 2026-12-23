//! Direct hand-written typestate baseline for the serialized Edge commands.
#![no_std]
#![forbid(unsafe_code)]
use tt_contracts::transfer::Transport;

struct Writable<'a>(&'a mut [u8; 1]);
struct Stopped<'a>(&'a mut [u8; 1]);
impl<'a> Writable<'a> {
    fn write(&mut self, v: u8) {
        self.0[0] = v;
    }
    fn stop(self) -> Stopped<'a> {
        Stopped(self.0)
    }
}
impl<'a> Stopped<'a> {
    fn release(self) -> &'a mut [u8; 1] {
        self.0
    }
}
enum Buffer<'a> {
    Home(&'a mut [u8; 1]),
    Writing(Writable<'a>),
    Stopped(Stopped<'a>),
}
struct Lane<'a, Q> {
    buf: Option<Buffer<'a>>,
    queue: Q,
    id: u16,
    wrote: bool,
    ended: bool,
    cancelled: bool,
    ready: bool,
}
pub struct WithQueue<'a, const N: usize, Q> {
    lanes: [Lane<'a, Q>; N],
    last: u16,
}
impl<'a, const N: usize, Q: Transport<u16>> WithQueue<'a, N, Q> {
    pub fn new(data: &'a mut [[u8; 1]; N]) -> Self {
        let mut it = data.iter_mut();
        Self {
            lanes: core::array::from_fn(|_| Lane {
                buf: Some(Buffer::Home(it.next().unwrap())),
                queue: Q::default(),
                id: 0,
                wrote: false,
                ended: false,
                cancelled: false,
                ready: false,
            }),
            last: 0,
        }
    }
    pub fn command(&mut self, op: u8, id: u16, v: u8) -> bool {
        use Buffer::*;
        if id == 0 {
            return false;
        }
        if op == 1 {
            let Some(l) = self.lanes.get_mut(v as usize) else {
                return false;
            };
            if l.id != 0 || self.last.checked_add(1) != Some(id) {
                return false;
            }
            let Some(Home(data)) = l.buf.take() else {
                unreachable!()
            };
            data[0] = 0;
            l.buf = Some(Writing(Writable(data)));
            l.id = id;
            self.last = id;
            l.wrote = false;
            l.ended = false;
            l.cancelled = false;
            return true;
        }
        let Some(l) = self.lanes.iter_mut().find(|l| l.id == id && !l.ready) else {
            return false;
        };
        match op {
            2 if !l.wrote && v <= 125 => {
                let Some(Writing(w)) = &mut l.buf else {
                    return false;
                };
                w.write(v);
                l.wrote = true;
            }
            3 if (l.wrote || l.cancelled) && matches!(l.buf, Some(Writing(_))) => {
                let Some(Writing(w)) = l.buf.take() else {
                    unreachable!()
                };
                l.buf = Some(Stopped(w.stop()));
            }
            4 if matches!(l.buf, Some(Stopped(_))) => {
                let Some(Stopped(s)) = l.buf.take() else {
                    unreachable!()
                };
                l.buf = Some(Home(s.release()));
            }
            5 if l.wrote && !l.ended && l.queue.push(id) && l.queue.pop() == Some(id) => {
                l.ended = true
            }
            6 if !l.cancelled => l.cancelled = true,
            _ => return false,
        }
        if matches!(l.buf, Some(Home(_))) {
            if l.cancelled {
                l.id = 0;
            } else if l.ended {
                l.ready = true;
            }
        }
        true
    }
    pub fn try_consume<T>(
        &mut self,
        id: u16,
        stage: impl FnOnce(u8) -> Option<T>,
    ) -> Option<(u8, T)> {
        let l = self.lanes.iter_mut().find(|l| l.id == id && l.ready)?;
        let Some(Buffer::Home(data)) = &l.buf else {
            unreachable!()
        };
        let sample = data[0];
        let value = stage(sample)?;
        l.id = 0;
        l.ready = false;
        Some((sample, value))
    }
}
