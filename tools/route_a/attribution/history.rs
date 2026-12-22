#![forbid(unsafe_code)]
mod owner;
use owner::Owner;
use tinkertoy_rs::{
    interaction::*,
    request::{Ring, Shift},
    transfer::*,
};
fn check<P: Protocol, Q: Transport<Message>, const D: bool, const C: bool>(
    q: &str,
    p: &str,
    v: &str,
) {
    type Base<P, Q> = Endpoint<P, Q, false, 1>;
    for mut w in 0..8u32.pow(6) {
        let mut a = Base::<P, Q>::default();
        let mut b = Owner::<P, Q, D, false, C>::default();
        let mut id = 0;
        for _ in 0..6 {
            match w % 8 {
                0 => {
                    let x = a.begin(0, 2);
                    assert_eq!(x, b.begin(0, 2));
                    if let Ok(n) = x {
                        id = n
                    }
                }
                1 => {
                    a.tick();
                    b.tick()
                }
                2 => assert_eq!(a.cancel(0, id), b.cancel(0, id)),
                3 => assert_eq!(a.response(id, 7), b.response(id, 7)),
                4 => assert_eq!(a.response(0, 9), b.response(0, 9)),
                5 => assert_eq!(a.receive(), b.receive()),
                6 => assert_eq!(a.barrier(id), b.barrier(id)),
                _ => assert_eq!(a.response(1, 1), b.response(1, 1)),
            }
            w /= 8
        }
        for _ in 0..4 {
            assert_eq!(a.receive(), b.receive())
        }
    }
    let mut b = Owner::<P, Q, D, false, C>::default();
    for i in 1..=u16::MAX {
        assert_eq!(b.begin(0, 1), Ok(i));
        assert!(b.response(
            if P::RETIRE == Retirement::Tagged {
                i
            } else {
                0
            },
            42
        ));
        assert_eq!(b.barrier(i), P::RETIRE == Retirement::Drain);
        assert_eq!(
            b.receive(),
            Some(Message {
                client: 0,
                id: i,
                result: ResultKind::Data(42)
            })
        )
    }
    assert_eq!(b.begin(0, 1), Err(Error::Exhausted));
    println!("{q},{p},{v},262144,65535,0");
}
fn main() {
    println!("queue,protocol,version,words,serials,differences");
    macro_rules! pair {
        ($q:ident,$p:ident) => {{
            check::<$p, $q<Message>, false, false>(stringify!($q), stringify!($p), "manual");
            check::<$p, $q<Message>, true, false>(stringify!($q), stringify!($p), "dynamic");
            check::<$p, $q<Message>, false, true>(stringify!($q), stringify!($p), "checked");
        }};
    }
    pair!(Shift, Tagged);
    pair!(Shift, OneShot);
    pair!(Shift, Draining);
    pair!(Ring, Tagged);
    pair!(Ring, OneShot);
    pair!(Ring, Draining);
}
