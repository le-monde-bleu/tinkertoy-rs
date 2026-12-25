//! Only pass validated readings to evaluate. The caller owns fault handling.
#![forbid(unsafe_code)]
use tinkertoy_rs::{modules::Pool, request::Queue};

#[derive(Debug, PartialEq, Eq)]
pub enum Fault {
    Capacity,
    Key,
    Order,
    Missing,
    Corrupt,
    Duplicate,
    Extra,
}

pub fn run<Q: Queue<usize>, P: Pool>([first, second]: [u8; 2]) -> Result<[u8; 2], Fault> {
    let mut q = Q::default();
    let mut p = P::default();
    let a = p.put(first).ok_or(Fault::Capacity)?;
    if !q.push(a) {
        return Err(Fault::Capacity);
    }
    let b = p.put(second).ok_or(Fault::Capacity)?;
    if cfg!(feature = "full") && (a >= 2 || b >= 2 || a == b) {
        return Err(Fault::Key);
    }
    if !q.push(b) {
        return Err(Fault::Capacity);
    }
    let mut read = |expected, original| {
        let key = q.pop().ok_or(Fault::Missing)?;
        if cfg!(feature = "full") && key != expected {
            return Err(Fault::Order);
        }
        let sample = p.take(key).ok_or(Fault::Missing)?;
        if cfg!(feature = "full") {
            if sample != original {
                return Err(Fault::Corrupt);
            }
            if p.take(key).is_some() {
                return Err(Fault::Duplicate);
            }
        }
        Ok(sample)
    };
    let result = [read(a, first)?, read(b, second)?];
    if cfg!(feature = "full") && q.pop().is_some() {
        return Err(Fault::Extra);
    }
    Ok(result)
}
