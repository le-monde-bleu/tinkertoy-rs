use tinkertoy_rs::{
    interaction::{Endpoint, Error, Message, ResultKind::*},
    request::{Ring, Shift},
    transfer::{Draining, OneShot, Protocol, Retirement, Tagged, Transport},
};

#[test]
fn shared_out_of_order_and_same_tick() {
    let mut s = Endpoint::<Tagged, Ring<Message>, true, 2>::default();
    let a = s.begin(0, 2).unwrap();
    let b = s.begin(1, 2).unwrap();
    assert_eq!(s.begin(0, 3), Err(Error::Busy));
    assert!(!s.cancel(1, a));
    assert!(s.response(b, 42));
    s.tick();
    s.tick();
    assert!(!s.response(a, 88) && !s.cancel(0, a));
    assert_eq!(
        s.receive(),
        Some(Message {
            client: 1,
            id: b,
            result: Data(42)
        })
    );
    assert_eq!(
        s.receive(),
        Some(Message {
            client: 0,
            id: a,
            result: Timeout
        })
    );
    assert_eq!(s.receive(), None)
}

#[test]
fn full_mailbox_reverse_and_refill() {
    let mut s = Endpoint::<Tagged, Shift<Message>, true, 2>::default();
    for i in 1..=2 {
        assert_eq!(s.begin(0, 1), Ok(i));
        s.tick();
    }
    let a = s.begin(0, 1).unwrap();
    let b = s.begin(1, 1).unwrap();
    assert!(s.response(b, 33));
    s.tick();
    assert_eq!(s.begin(0, 1), Err(Error::Busy));
    assert_eq!(s.receive().unwrap().id, 1);
    let c = s.begin(1, 1).unwrap();
    assert!(s.cancel(1, c));
    for expected in [2, b, a, c] {
        assert_eq!(s.receive().unwrap().id, expected)
    }
    assert_eq!(s.receive(), None)
}
#[test]
fn neither_elapsed_time_nor_wrong_ack_clears_quarantine() {
    let mut s = Endpoint::<Draining, Shift<Message>, true, 1>::default();
    let a = s.begin(1, 2).unwrap();
    assert!(s.cancel(1, a));
    for _ in 0..1024 {
        s.tick();
        assert!(!s.response(0, 55));
        assert!(!s.barrier(a + 1));
        assert_eq!(s.begin(0, 1), Err(Error::Busy))
    }
    assert!(s.barrier(a));
    assert_eq!(s.begin(0, 2), Ok(2));
    assert!(!s.barrier(a));
    assert!(s.response(0, 3));
    assert_eq!(s.begin(0, 1), Err(Error::Busy));
    assert!(s.barrier(2));
}
#[test]
fn no_session_wrap() {
    let mut s = Endpoint::<OneShot, Ring<Message>, false, 1>::default();
    assert_eq!(s.begin(1, 1), Err(Error::Invalid));
    assert_eq!(s.begin(0, 0), Err(Error::Invalid));
    for i in 1..=u16::MAX {
        assert_eq!(s.begin(0, 1), Ok(i));
        assert!(s.response(0, 0));
        assert_eq!(s.receive().unwrap().id, i)
    }
    assert_eq!(s.begin(0, 1), Err(Error::Exhausted));
}
#[test]
fn duplicate_raw_terminal_outside_oneshot_contract() {
    // A peer that lies about uniqueness is indistinguishable on this wire.
    let mut s = Endpoint::<OneShot, Ring<Message>, false, 1>::default();
    s.begin(0, 1).unwrap();
    s.tick();
    s.receive();
    assert!(!s.response(0, 7));
    s.begin(0, 1).unwrap();
    assert!(s.response(0, 7));
    assert_eq!(s.receive().unwrap().result, Data(7))
}

// Independent one-client oracle. Represent ready plus held as one deque.
// Count the overflow records as occupied buffers, without slot indices.
fn compare<P: Protocol, Q: Transport<Message>, const B: usize>() {
    use std::collections::VecDeque;
    let tagged = P::RETIRE == Retirement::Tagged;
    for word in 0..7u32.pow(6) {
        let mut input = word;
        let mut s = Endpoint::<P, Q, false, B>::default();
        let mut messages = VecDeque::new();
        let mut active = None;
        let mut guard = false;
        let mut id = 0;
        for _ in 0..6 {
            let op = input % 7;
            input /= 7;
            let mut done = None;
            match op {
                0 => {
                    if guard || active.is_some() || messages.len() == 2 + B {
                        assert_eq!(s.begin(0, 2), Err(Error::Busy))
                    } else {
                        id += 1;
                        active = Some(2);
                        assert_eq!(s.begin(0, 2), Ok(id))
                    }
                }
                1 => {
                    s.tick();
                    if let Some(n) = active.as_mut() {
                        *n -= 1;
                        if *n == 0 {
                            done = Some(Timeout)
                        }
                    }
                }
                2 => {
                    assert_eq!(s.cancel(0, id), active.is_some());
                    if active.is_some() {
                        done = Some(Cancelled)
                    }
                }
                3 => {
                    assert_eq!(
                        s.response(if tagged { id } else { 0 }, 33),
                        active.is_some()
                    );
                    if active.is_some() {
                        done = Some(Data(33))
                    } else if P::RETIRE == Retirement::Single {
                        guard = false
                    }
                }
                4 => {
                    assert_eq!(s.barrier(id), guard && P::RETIRE == Retirement::Drain);
                    if P::RETIRE == Retirement::Drain {
                        guard = false
                    }
                }
                5 => assert_eq!(s.receive(), messages.pop_front()),
                _ => assert!(!s.response(if tagged { id.saturating_sub(1) } else { 1 }, 1)),
            }
            if let Some(result) = done {
                messages.push_back(Message {
                    client: 0,
                    id,
                    result,
                });
                active = None;
                guard = match P::RETIRE {
                    Retirement::Tagged => false,
                    Retirement::Drain => true,
                    Retirement::Single => !matches!(result, Data(_)),
                };
            }
        }
        while let Some(expected) = messages.pop_front() {
            assert_eq!(s.receive(), Some(expected))
        }
        assert_eq!(s.receive(), None);
    }
}
#[test]
fn mailbox_model() {
    macro_rules! queues {
        ($p:ty) => {{
            compare::<$p, Shift<Message>, 1>();
            compare::<$p, Shift<Message>, 2>();
            compare::<$p, Ring<Message>, 1>();
            compare::<$p, Ring<Message>, 2>();
        }};
    }
    queues!(Tagged);
    queues!(Draining);
    queues!(OneShot);
}
