//! Identical action stream for built-in and downstream assemblies.
#![cfg_attr(target_os = "none", no_std, no_main)]
use core::hint::black_box;
use tinkertoy_rs::{
    events::RegisterError,
    modules::*,
    request::Ring,
    runtime::Id,
    transfer::{Notice, OneShot, Phase},
};
include!(env!("ASSEMBLY"));
type Worker<'a> = Sampler<'a, OneShot, Ring<()>, { u32::MAX }, Control>;
#[no_mangle]
pub static OBJECT_BYTES: u32 = core::mem::size_of::<(Input, Worker<'static>)>() as u32;

fn step(a: &mut Worker<'_>, inbox: &mut Input, op: u32, v: u8) -> u32 {
    let id = Id(1 + (v & 1));
    match op {
        0 | 1 => match inbox.post(id, v) {
            Ok(()) => 1,
            Err(Rejected::Storage) => 2,
            Err(Rejected::Queue) => 3,
            Err(Rejected::Missing) => 4,
        },
        2 => match inbox.remove(id) {
            Ok(()) => 5,
            Err(RegisterError::Busy) => 6,
            Err(RegisterError::Missing) => 7,
            _ => panic!(),
        },
        3 => {
            inbox.bind(id, v as usize + 1).unwrap();
            8
        }
        _ => {
            let Some((handler, sample)) = inbox.receive() else {
                return 9;
            };
            a.start().unwrap();
            assert_eq!(a.state().0, 0);
            if op == 5 {
                assert!(a.cancel())
            }
            if op == 6 {
                a.restart()
            }
            assert!(a.write(sample));
            assert!(a.signal() == Notice::Queued);
            assert!(a.stop() && a.release());
            let mut result = 10;
            let done = a.dispatch(|_, x| result = 11 + ((handler as u32) << 8) + u32::from(x));
            assert_eq!(done, op == 4);
            assert_eq!((a.state().0, a.state().1), (1, Phase::Free));
            result
        }
    }
}

#[cfg(not(target_os = "none"))]
#[derive(Default)]
struct Reference {
    values: std::collections::VecDeque<(usize, u8)>,
    table: [Option<u32>; 2],
    last: Option<u8>,
}
#[cfg(not(target_os = "none"))]
impl Reference {
    fn run(&mut self, op: u32, v: u8) -> u32 {
        let i = usize::from(v & 1);
        match op {
            0 | 1 => {
                if self.table[i].is_none() {
                    return 4;
                }
                if self.values.len() == POOL {
                    return 2;
                }
                if self.values.len() == QUEUE {
                    return 3;
                }
                self.values.push_back((i, v));
                1
            }
            2 => {
                if self.values.iter().any(|x| x.0 == i) {
                    6
                } else if self.table[i].take().is_some() {
                    5
                } else {
                    7
                }
            }
            3 => {
                self.table[i] = Some(v as u32 + 1);
                8
            }
            _ => {
                let Some((j, x)) = self.values.pop_front() else {
                    return 9;
                };
                if op == 6 {
                    self.last = None
                }
                if op != 4 {
                    return 10;
                }
                self.last = Some(x);
                11 + self.table[j].unwrap() * 256 + x as u32
            }
        }
    }
}
fn exercise(mut word: u32) -> u32 {
    let mut buf = [0];
    let mut inbox = Input::default();
    let mut a = Worker::new(&mut buf);
    black_box((&mut inbox, &mut a));
    inbox.bind(Id(1), 1).unwrap();
    inbox.bind(Id(2), 2).unwrap();
    #[cfg(not(target_os = "none"))]
    let mut oracle = Reference {
        table: [Some(1), Some(2)],
        ..Default::default()
    };
    let mut digest = 0u32;
    for i in 0..8 {
        let op = if i >= 5 { 4 } else { word % 7 };
        let v = if op <= 1 {
            ((word as u8) & 254) | op as u8
        } else {
            word as u8
        };
        word /= 7;
        let result = step(&mut a, &mut inbox, black_box(op), v);
        #[cfg(not(target_os = "none"))]
        {
            assert_eq!(result, oracle.run(op, v));
            assert_eq!(a.state(), (1, Phase::Free, oracle.last));
        }
        digest = digest.rotate_left(3) ^ result;
    }
    black_box((&mut inbox, &mut a));
    digest
}
#[cfg(target_os = "none")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}
#[cfg(target_os = "none")]
#[no_mangle]
pub extern "C" fn probe(input: u32) -> u32 {
    black_box(&OBJECT_BYTES);
    exercise(input)
}
#[cfg(not(target_os = "none"))]
fn main() {
    let mut digest = 0u32;
    for word in 0..7u32.pow(5) {
        digest = digest.wrapping_add(exercise(word))
    }
    println!("{digest}");
}
