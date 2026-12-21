//! Two-client model: absolute deadlines, completion order, no physical slot mapping.
#![forbid(unsafe_code)]
use std::collections::VecDeque;
use tinkertoy_rs::{
    interaction::{Endpoint, Error, Message, ResultKind::*},
    request::{Ring, Shift},
    transfer::{Tagged, Transport},
};

fn run<Q: Transport<Message>>(name: &str) {
    let mut counts = [0u64; 6];
    for seed in 1..=128u32 {
        let mut rng = seed;
        let mut dev = Endpoint::<Tagged, Q, true, 2>::default();
        let mut pending = [None::<(u16, u32)>; 2];
        let mut ready = VecDeque::<Message>::new();
        let mut now = 0;
        let mut last = 0u16;
        for _ in 0..8192 {
            rng = rng.wrapping_mul(1664525).wrapping_add(1013904223);
            let client = ((rng >> 15) & 1) as u8;
            let i = client as usize;
            let op = (rng >> 24) % 8;
            let token = pending[i].map_or(last, |x| x.0);
            let id = if rng & 8 != 0 {
                token
            } else {
                last.saturating_sub(2)
            };
            match op {
                0 | 1 | 2 => {
                    // Disjoint deadline parity avoids assuming an order on ties.
                    let ticks = 2 + ((rng >> 3) % 3) * 2 + ((now + u32::from(client)) & 1);
                    let used = pending.iter().flatten().count() + ready.len().saturating_sub(2);
                    if pending[i].is_some() || used == 2 {
                        assert_eq!(dev.begin(client, ticks as u16), Err(Error::Busy));
                        counts[1] += 1;
                    } else {
                        last += 1;
                        assert_eq!(dev.begin(client, ticks as u16), Ok(last));
                        pending[i] = Some((last, now + ticks));
                        counts[0] += 1;
                    }
                }
                3 => {
                    dev.tick();
                    now += 1;
                    for (owner, slot) in pending.iter_mut().enumerate() {
                        if let Some((serial, end)) = *slot {
                            if now == end {
                                *slot = None;
                                ready.push_back(Message {
                                    client: owner as u8,
                                    id: serial,
                                    result: Timeout,
                                });
                                counts[2] += 1;
                            }
                        }
                    }
                }
                4 | 5 => {
                    let matches = pending.iter().position(|p| p.is_some_and(|x| x.0 == id));
                    assert_eq!(dev.response(id, rng as u8), matches.is_some());
                    if let Some(owner) = matches {
                        pending[owner] = None;
                        ready.push_back(Message {
                            client: owner as u8,
                            id,
                            result: Data(rng as u8),
                        });
                        counts[3] += 1;
                    } else {
                        counts[5] += 1
                    }
                }
                6 => {
                    let ok = pending[i].is_some_and(|o| o.0 == id);
                    assert_eq!(dev.cancel(client, id), ok);
                    if ok {
                        pending[i] = None;
                        ready.push_back(Message {
                            client,
                            id,
                            result: Cancelled,
                        });
                        counts[4] += 1;
                    }
                }
                _ => assert_eq!(dev.receive(), ready.pop_front()),
            }
        }
        for (c, p) in pending.iter().enumerate() {
            if let Some((id, _)) = *p {
                assert!(dev.cancel(c as u8, id));
                ready.push_back(Message {
                    client: c as u8,
                    id,
                    result: Cancelled,
                });
                counts[4] += 1;
            }
        }
        while let Some(m) = ready.pop_front() {
            assert_eq!(dev.receive(), Some(m))
        }
        assert_eq!(dev.receive(), None);
    }
    let [started, busy, expired, data, cancelled, stale] = counts;
    assert_eq!(started, expired + data + cancelled);
    println!("{name},128,8192,{started},{busy},{expired},{data},{cancelled},{stale}");
}
fn main() {
    println!("queue,seeds,steps_per_seed,started,busy,expired,data,cancelled,unmatched");
    run::<Ring<Message>>("Ring");
    run::<Shift<Message>>("Shift");
}
