//! Model the two-slot controller independently from its allocator.
//! One live parent at priority 1 and a recyclable priority-3 worker.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    controller::Failure,
    memory::{Book, Buddy, FreeList},
};
use tt_resource_guards::Tasks;
fn visit<B: Book>(provider: B, word: usize, depth: usize) {
    let mut t = Tasks::new(provider, 128).unwrap();
    let mut extents = [false; 2];
    let mut finished = 0;
    let mut accepted = 0;
    let p = t
        .create(64, 1, |b| {
            assert_eq!((b.offset(), b.size()), (0, 64));
            extents[0] = true;
            Some(0)
        })
        .unwrap();
    let mut child = None;
    let mut running = false;
    let mut retired = None;
    let mut seq = word;
    for step in 0..depth {
        let op = seq % 7;
        seq /= 7;
        match op {
            0 | 1 => {
                let result = t.create(64, 3, |b| {
                    assert_eq!((b.offset(), b.size()), (64, 64));
                    assert!(!extents[1]);
                    (op == 0).then_some(b.offset())
                });
                if child.is_some() {
                    assert_eq!(result, Err(Failure::Full))
                } else if op == 1 {
                    assert_eq!(result, Err(Failure::InvalidEntry))
                } else {
                    child = Some(result.unwrap());
                    extents[1] = true;
                    running = true;
                    accepted += 1;
                }
            }
            2 if running => {
                t.block().unwrap();
                running = false;
            }
            3 if child.is_some() && !running => {
                t.wake(child.unwrap()).unwrap();
                running = true;
            }
            4 if child.is_some() => {
                let result = t.kill(child.unwrap(), |_| finished += 1);
                if running {
                    assert_eq!(result, Err(Failure::NotRunnable))
                } else {
                    result.unwrap();
                    retired = child.take();
                    extents[1] = false;
                }
            }
            5 if running => {
                t.exit_on_kernel_stack(|_| finished += 1).unwrap();
                retired = child.take();
                extents[1] = false;
                running = false;
            }
            6 if retired.is_some() => {
                assert_eq!(
                    t.kill(retired.unwrap(), |_| panic!()),
                    Err(Failure::NotFound)
                );
                assert_eq!(t.wake(retired.unwrap()), Err(Failure::NotFound));
            }
            _ => {}
        }
        assert_eq!(
            t.current(),
            if running { child } else { Some(p) },
            "{word} {step}"
        );
        assert_eq!(finished + usize::from(child.is_some()), accepted);
        assert_eq!(extents, [true, child.is_some()]);
    }
    if let Some(c) = child {
        if running {
            t.exit_on_kernel_stack(|_| finished += 1).unwrap()
        } else {
            t.kill(c, |_| finished += 1).unwrap()
        }
    }
    assert_eq!(finished, accepted);
    t.exit_on_kernel_stack(|_| {}).unwrap();
    t.create(128, 1, |b| {
        assert_eq!((b.offset(), b.size()), (0, 128));
        Some(0)
    })
    .unwrap();
}
#[test]
fn stack_reference() {
    let depth: usize = if cfg!(miri) { 2 } else { 6 };
    let words = 7usize.pow(depth as u32);
    for word in 0..words {
        visit(FreeList::<2>::new(128), word, depth);
        visit(Buddy::<1>::new(64, 2), word, depth);
    }
    println!("depth={depth} words={words} providers=2");
}
