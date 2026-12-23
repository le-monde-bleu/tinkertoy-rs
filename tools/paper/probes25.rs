#![forbid(unsafe_code)]
use std::collections::VecDeque;
use tinkertoy_rs::{
    controller::Controller,
    events::{RegisterError, Registry},
    identity::{Domain, Lookup, Remove, Replace, Requests, Ticket},
    interaction::{Endpoint, Error, Message, ResultKind::*},
    interfaces::{modules::Scheduler, Pool},
    memory::{Allocator, Constant, FreeList},
    modules::Slots,
    request::{Ring, Shift},
    runtime::{Id, Sensor, Valve},
    transfer::{Channel, Draining, Notice, OneShot, Tagged, Transport},
};

// Oracle: an unbounded chronological list plus reservations. It has no
// circular indices or first-held pointer. Items beyond index 1 retain a slot.
#[derive(Default)]
struct Model {
    waiting: [Option<(u8, u16, u8)>; 2],
    done: VecDeque<(usize, Message)>,
    last: u16,
}
impl Model {
    fn finish(&mut self, i: usize, result: tinkertoy_rs::interaction::ResultKind) {
        let (client, id, _) = self.waiting[i].take().unwrap();
        self.done.push_back((i, Message { client, id, result }));
    }
    fn step<Q: Transport<Message>>(
        &mut self,
        e: &mut Endpoint<Tagged, Q, true, 2>,
        op: u8,
    ) -> bool {
        let c = op % 2;
        match op {
            0 | 1 => {
                let free = (0..2).find(|i| {
                    self.waiting[*i].is_none() && !self.done.iter().skip(2).any(|(s, _)| s == i)
                });
                let expected = if self.waiting.iter().flatten().any(|w| w.0 == c) {
                    Err(Error::Busy)
                } else if let Some(i) = free {
                    self.last += 1;
                    self.waiting[i] = Some((c, self.last, 1));
                    Ok(self.last)
                } else {
                    Err(Error::Busy)
                };
                e.begin(c, 1) == expected
            }
            2..=5 => {
                let pos = self
                    .waiting
                    .iter()
                    .position(|w| w.is_some_and(|w| w.0 == c));
                let id = pos.map_or(0, |i| self.waiting[i].unwrap().1);
                if let Some(i) = pos {
                    self.finish(i, if op < 4 { Data(c + 41) } else { Cancelled })
                }
                (if op < 4 {
                    e.response(id, c + 41)
                } else {
                    e.cancel(c, id)
                }) == pos.is_some()
            }
            6 => {
                for i in 0..2 {
                    if self.waiting[i].is_some() {
                        self.finish(i, Timeout)
                    }
                }
                e.tick();
                true
            }
            7 => e.receive() == self.done.pop_front().map(|(_, m)| m),
            _ => {
                let old = self.last.saturating_sub(1);
                let i = self
                    .waiting
                    .iter()
                    .position(|w| w.is_some_and(|x| x.1 == old));
                if let Some(i) = i {
                    self.finish(i, Data(99))
                }
                e.response(old, 99) == i.is_some()
            }
        }
    }
}
fn ipc<Q: Transport<Message>>(name: &str) {
    for index in 0..9usize.pow(6) {
        let mut e = Endpoint::<Tagged, Q, true, 2>::default();
        let mut m = Model::default();
        let mut digits = index;
        for step in 0..6 {
            let op = (digits % 9) as u8;
            digits /= 9;
            assert!(
                m.step(&mut e, op),
                "queue {name}, base9 index {index} low digit first, prefix {}",
                step + 1
            );
        }
        for _ in 0..5 {
            assert!(m.step(&mut e, 7), "drain {index}")
        }
    }
    for seed in 1..=32u32 {
        let mut x = seed;
        let mut e = Endpoint::<Tagged, Q, true, 2>::default();
        let mut m = Model::default();
        for i in 1..=8192 {
            x ^= x << 13;
            x ^= x >> 17;
            x ^= x << 5;
            assert!(
                m.step(&mut e, (x % 9) as u8),
                "{name} seed={seed} prefix={i}"
            );
        }
        for _ in 0..5 {
            assert!(m.step(&mut e, 7))
        }
    }
    // Fill the mailbox, complete both additional slots out of issue order,
    // admit another waiter as soon as exactly one retained slot is released.
    let mut e = Endpoint::<Tagged, Q, true, 2>::default();
    let mut m = Model::default();
    for op in [0, 1, 2, 3, 0, 1, 3, 2, 1, 7, 1, 6, 7, 7, 7, 7, 7] {
        assert!(m.step(&mut e, op))
    }
    println!("ipc,{name},531441,262144,none");
}
fn loans<Q: Transport<Ticket>>(name: &str) {
    for order in [[0, 1, 2], [0, 2, 1], [2, 0, 1]] {
        for at in 0..=3 {
            let mut data = [0];
            let mut c = Channel::<Tagged, 1, Q>::new(&mut data).unwrap();
            let mut loan = Some(c.submit().unwrap());
            loan.as_mut().unwrap().bytes()[0] = 80;
            let mut proof = None;
            let mut returned = false;
            for (i, op) in order.into_iter().enumerate() {
                if i == at {
                    assert!(c.cancel());
                }
                match op {
                    0 => proof = Some(loan.take().unwrap().stop()),
                    1 => {
                        c.give_back(proof.take().unwrap()).unwrap();
                        returned = true
                    }
                    _ if !(at <= i && returned) => assert_eq!(c.advance_device(), Notice::Queued),
                    _ => {}
                }
                assert_eq!(c.poll(), (at == 3 && i == 2).then_some([80]));
                if i < 2 && !(at <= i && returned) {
                    assert!(c.submit().is_err())
                }
            }
            assert_eq!(c.submit().unwrap().bytes(), &[0]);
        }
    }
    let (mut a, mut b) = ([0], [0]);
    let mut c = Channel::<Tagged, 1, Q, 2>::new(&mut a).unwrap();
    let mut d = Channel::<Tagged, 1, Q>::new(&mut b).unwrap();
    let first = c.submit().unwrap();
    let foreign = d.submit().unwrap();
    c.advance_device();
    d.advance_device();
    let stale = c.notification().unwrap();
    let wrong = d.notification().unwrap();
    assert!(c.cancel());
    let back = c.give_back(foreign.stop()).unwrap_err();
    d.give_back(back).unwrap();
    c.give_back(first.stop()).unwrap();
    let mut second = c.submit().unwrap();
    second.bytes()[0] = 79;
    c.give_back(second.stop()).unwrap();
    assert!(c.replay(wrong));
    assert!(!c.replay(stale));
    assert_eq!(c.advance_device(), Notice::Backpressure);
    for _ in 0..2 {
        assert_eq!(c.poll(), None)
    }
    assert!(c.replay(stale));
    assert_eq!(c.poll(), None);
    for _ in 0..1024 {
        assert!(c.submit().is_err())
    }
    assert_eq!(c.advance_device(), Notice::Queued);
    assert_eq!(c.poll(), Some([79]));
    assert_eq!(
        c.submit().err(),
        Some(tinkertoy_rs::transfer::Refusal::Exhausted)
    );
    println!("device,{name},12,1024,none");
}
fn source() {
    // Deliberately violate OneShot's producer assumption, not a legal trace.
    let mut e = Endpoint::<OneShot, Ring<Message>, false, 1>::default();
    assert_eq!(e.begin(0, 1), Ok(1));
    assert!(e.cancel(0, 1));
    e.receive();
    assert_eq!(e.begin(0, 1), Err(Error::Busy));
    assert!(!e.response(0, 42));
    assert_eq!(e.begin(0, 1), Ok(2));
    assert!(e.response(0, 42));
    assert_eq!(
        e.receive().unwrap(),
        Message {
            client: 0,
            id: 2,
            result: Data(42)
        }
    );
    println!("negative,OneShot,1,0,beginA cancelA read busy lateA beginB duplicateA readB=42");
    let mut e = Endpoint::<Draining, Shift<Message>, false, 1>::default();
    e.begin(0, 1).unwrap();
    e.tick();
    e.receive();
    assert!(!e.barrier(2));
    for _ in 0..1024 {
        assert_eq!(e.begin(0, 1), Err(Error::Busy))
    }
    assert!(e.barrier(1));
    assert_eq!(e.begin(0, 1), Ok(2));
    assert!(e.response(0, 42));
    assert_eq!(e.receive().unwrap().result, Data(42));
    println!("negative,Draining,1,1024,beginA timeout read falseBarrierA beginB lateA readB=42");
}
#[derive(Default)]
struct Sparse(Vec<(Id, usize)>);
impl Lookup for Sparse {
    fn lookup(&self, id: Id) -> Option<usize> {
        self.0.iter().find(|p| p.0 == id).map(|p| p.1)
    }
}
impl Replace for Sparse {
    fn replace(&mut self, id: Id, v: usize) -> Result<(), RegisterError> {
        if !(1..=3).contains(&id.0) || v == 0 {
            return Err(RegisterError::Invalid);
        }
        self.0.retain(|p| p.0 != id);
        self.0.push((id, v));
        Ok(())
    }
}
impl Remove for Sparse {
    fn clear(&mut self, id: Id) -> Result<(), RegisterError> {
        if !(1..=3).contains(&id.0) {
            return Err(RegisterError::Invalid);
        }
        let i = self
            .0
            .iter()
            .position(|p| p.0 == id)
            .ok_or(RegisterError::Missing)?;
        self.0.remove(i);
        Ok(())
    }
}
fn events<S: Scheduler<4>, R: Remove>(table: R, pre: bool) {
    let mut d = Domain::<S, _>::bind(table);
    for n in 1..=3 {
        d.register(Id(n), 100 + n as usize).unwrap()
    }
    assert_eq!(d.post(Id(1), 900), Ok(Some(101)));
    assert_eq!(d.post(Id(3), 800), Ok(pre.then_some(103)));
    for id in [Id(1), Id(3)] {
        assert_eq!(d.unregister(id), Err(RegisterError::Busy));
        d.register(id, 200 + id.0 as usize).unwrap();
    }
    if pre {
        assert_eq!(d.complete(), Some((800, None)));
        assert_eq!(d.unregister(Id(1)), Err(RegisterError::Busy));
        assert_eq!(d.complete(), Some((900, None)));
    } else {
        assert_eq!(d.complete(), Some((900, Some(203))));
        assert_eq!(d.complete(), Some((900, None)));
    }
    assert_eq!(d.post(Id(1), 700), Ok(Some(201)));
    assert_eq!(d.complete(), Some((700, None)));
    d.unregister(Id(1)).unwrap();
    assert!(d.post(Id(1), 700).is_err());
}
#[derive(Default)]
struct Incomplete(Valve);
impl Scheduler<4> for Incomplete {
    fn post(&mut self, id: Id, sp: usize) -> Result<Option<Id>, Id> {
        self.0.post(id, sp)
    }
    fn busy(&self, id: Id) -> bool {
        id.0 == 1 && self.0.busy(id)
    }
    fn complete(&mut self) -> Option<(usize, Option<Id>)> {
        self.0.complete()
    }
}
fn schedules() {
    for dense in [false, true] {
        if dense {
            events::<Sensor, _>(Registry::new([1; 4]), true);
            events::<Valve, _>(Registry::new([1; 4]), false);
        } else {
            events::<Sensor, _>(Sparse::default(), true);
            events::<Valve, _>(Sparse::default(), false);
        }
    }
    println!("registry,dense+sparse,4,0,none");
    let mut d = Domain::<Incomplete, _>::bind(Registry::new([1; 4]));
    d.post(Id(1), 900).unwrap();
    d.post(Id(3), 800).unwrap();
    assert_eq!(d.unregister(Id(3)),Err(RegisterError::Busy));
    assert_eq!(d.complete_id(), Some((900, Some(Id(3)))));
    assert_eq!(d.lookup(Id(3)), Some(1));
    println!("guarded,missing_busy,1,0,run1 queue3 unregister3=busy");
}

fn task() {
    let mut c =
        Controller::<_, Constant<8>, 2, 4, true>::new(Allocator::new(FreeList::<2>::new(128)), 2);
    c.create(64, 1, |b| Some(b.offset())).unwrap();
    for _ in 0..256 {
        assert!(c.create(64, 3, |_| None).is_err());
        assert!(c.get(1).is_none() && c.current() == Some(0));
        let old = c.create(64, 3, |b| Some(b.offset())).unwrap();
        let mut r = Requests::<2>::new().unwrap();
        let a = r.begin().unwrap();
        c.block().unwrap();
        let mut calls = 0;
        c.kill_with(old, |_| calls += 1).unwrap();
        assert!(c.kill_with(old, |_| calls += 1).is_err());
        assert_eq!(calls, 1);
        assert!(r.cancel());
        assert!(c.wake(old).is_err());
        let new = c.create(64, 3, |b| Some(b.offset())).unwrap();
        assert_eq!(old, new);
        c.block().unwrap();
        let b = r.begin().unwrap();
        if r.accept(a) {
            c.wake(old).unwrap()
        }
        assert_eq!(c.current(), Some(0));
        assert!(r.accept(b));
        c.wake(new).unwrap();
        assert_eq!(c.current(), Some(new));
        c.block().unwrap();
        c.wake(old).unwrap();
        assert_eq!(c.current(), Some(new));
        c.block().unwrap();
        c.kill(new).unwrap();
    }
    println!("task,ticket,256,0,none");
    println!("negative,raw_slot,256,0,block kill recreate block wake_old=running");
}
fn pools<P: Pool>() {
    let mut p = P::default();
    let a = p.put(79).unwrap();
    let b = p.put(80).unwrap();
    assert_ne!(a, b);
    assert!(p.put(1).is_none());
    assert_eq!(p.take(b), Some(80));
    assert_eq!(p.take(b), None);
    assert_eq!(p.take(a), Some(79));
}
#[derive(Default)]
struct Overwrite(Option<u8>);
impl Pool for Overwrite {
    fn put(&mut self, v: u8) -> Option<usize> {
        self.0 = Some(v);
        Some(0)
    }
    fn take(&mut self, _: usize) -> Option<u8> {
        self.0.take()
    }
}
fn main() {
    println!("suite,provider,cases,extra_steps,first_deviation");
    schedules();
    pools::<Slots>();
    pools::<bitmap::Storage>();
    println!("pool,slots+bitmap,2,0,none");
    let mut p = Overwrite::default();
    let k = p.put(79).unwrap();
    assert_eq!(p.put(80), Some(k));
    assert_eq!(p.take(k), Some(80));
    println!("negative,overwrite,1,0,put79 put80=same_key");
    loans::<Ring<Ticket>>("Ring");
    loans::<Shift<Ticket>>("Shift");
    source();
    task();
    ipc::<Ring<Message>>("Ring");
    ipc::<Shift<Message>>("Shift");
}
