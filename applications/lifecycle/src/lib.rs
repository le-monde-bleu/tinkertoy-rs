#![no_std]
#![forbid(unsafe_code)]

use core::hint::black_box;
use tt_api::{Batch, Tasks};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    Creation,
    Identity,
    Wake,
    Guard,
    Capacity,
    Output,
}
fn sent(ok: bool) -> Result<(), Error> {
    if ok {
        Ok(())
    } else {
        Err(Error::Output)
    }
}
#[inline(always)]
pub fn child(port: &mut impl Tasks) -> Result<(), Error> {
    let guard = [0x55u8; 16];
    black_box(&guard);
    sent(port.send(&black_box(*b"start ")))?;
    port.block();
    if black_box(&guard) != &[0x55; 16] {
        return Err(Error::Guard);
    }
    sent(port.send(&black_box(*b"resume ")))
}
#[inline(always)]
pub fn parent(port: &mut impl Tasks) -> Result<(), Error> {
    for _ in 0..6 {
        let id = port.spawn_child().ok_or(Error::Creation)?;
        if id != 1 {
            return Err(Error::Identity);
        }
        sent(port.send(&black_box(*b"parent ")))?;
        if !port.wake(id) {
            return Err(Error::Wake);
        }
        sent(port.send(&black_box(*b"exit\n")))?;
    }
    Ok(())
}
pub const BATCHES: usize = 8;
pub fn worker(port: &mut impl Batch) -> Result<(), Error> {
    let id = port.current();
    if !(1..=3).contains(&id) {
        return Err(Error::Identity);
    }
    sent(port.send(&black_box([b'0' + id as u8])))
}
pub fn batches(port: &mut impl Batch) -> Result<(), Error> {
    for batch in 0..BATCHES {
        let guard = black_box([batch as u8; 32]);
        for i in 1..=3 {
            if port.spawn_worker() != Some(i) {
                return Err(Error::Identity);
            }
        }
        if port.spawn_worker().is_some() {
            return Err(Error::Capacity);
        }
        port.handoff(batch);
        if black_box(guard) != [batch as u8; 32] {
            return Err(Error::Guard);
        }
        port.finish(batch);
    }
    Ok(())
}
