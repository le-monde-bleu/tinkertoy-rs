#![forbid(unsafe_code)]

mod model;
use std::{hint::black_box, time::Instant};
fn main() {
    let mut args = std::env::args().skip(1);
    let input = std::fs::read(args.next().unwrap()).unwrap();
    let mut p = 0;
    let mut rejects = 0;
    let mut mismatches = 0;
    while p < input.len() {
        let len = input[p] as usize;
        p += 1;
        let mut s = model::System::default();
        for _ in 0..len {
            let answer = s.step(input[p]);
            mismatches += usize::from(answer != input[p + 1]);
            rejects += usize::from(answer < 128);
            p += 2;
        }
    }
    print!(
        "{} {} {}",
        mismatches,
        rejects,
        std::mem::size_of::<model::System>()
    );
    if let Some(file) = args.next() {
        let data = std::fs::read(file).unwrap();
        for _ in 0..11 {
            let start = Instant::now();
            let mut sum = 0u64;
            for _ in 0..50000 {
                let mut s = model::System::default();
                for &b in black_box(data.as_slice()) {
                    sum += s.step(b) as u64;
                }
                black_box(&s);
            }
            black_box(sum);
            print!(" {}", start.elapsed().as_nanos());
        }
    }
    println!()
}
