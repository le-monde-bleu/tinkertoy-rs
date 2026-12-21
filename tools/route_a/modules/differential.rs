//! Compare exactly the shared transition surface. Scan has no quantum.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    modules::Scheduler,
    scheduler::{assembly::*, Multi},
};
fn action(s: &mut impl Scheduler, op: u32) -> Outcome {
    match op {
        0 => s.send(Create(0, 1)),
        1 => s.send(Create(1, 3)),
        2 => s.send(Create(1, 1)),
        3 => s.send(Block),
        4 => s.send(Wake(1)),
        5 => s.send(Wake(0)),
        6 => s.send(Terminate),
        7 => s.send(Kill(1)),
        8 => s.send(Kill(0)),
        9 => s.send(Create(2, 1)),
        10 => s.send(Create(0, 4)),
        _ => s.send(Create(2, 4)),
    }
}
fn main() {
    let mut rejected = 0;
    for word in 0..12u32.pow(5) {
        let mut n = word;
        let mut a = Multi::<2, 4, true>::empty();
        let mut b = scan::Scan::empty();
        for _ in 0..5 {
            let op = n % 12;
            n /= 12;
            let x = action(&mut a, op);
            assert_eq!(x, action(&mut b, op), "word {word} op {op}");
            rejected += usize::from(x.is_err());
            assert_eq!(a.current(), b.current());
            for i in 0..3 {
                assert_eq!((a.state(i), a.level(i)), (b.state(i), b.level(i)))
            }
        }
    }
    println!("words,steps,rejected,divergences");
    println!("{},{},{},0", 12u32.pow(5), 5 * 12u32.pow(5), rejected);
}
