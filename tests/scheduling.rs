#[path = "../apps/reference/monitor.rs"]
mod monitor;
use monitor::{Event::*, *};
use tinkertoy_rs::kernel::*;
#[test]
fn compare() {
    let mut trace = vec![];
    demo(&mut Monitor::new(), |e| trace.push(e)).unwrap();
    assert_eq!(
        trace,
        [Timer(25), Dry, ReaderDone, Timer(65), Wet, ReaderDone]
    );
    trace.clear();
    demo(&mut Baseline::new(), |e| trace.push(e)).unwrap();
    assert_eq!(
        trace,
        [Timer(25), ReaderDone, Dry, Timer(65), ReaderDone, Wet]
    );
}
#[test]
fn overflow_preserves_resume_and_queued_event() {
    let mut k = Kernel::<Event, Highest, Preempt, 1>::new();
    let mut trace = vec![];
    let mut r = Reader {
        threshold: 40,
        observe: |e| trace.push(e),
    };
    assert_eq!(k.step(&mut r), Ok(false));
    k.post(Timer(40)).unwrap();
    k.post(ReaderDone).unwrap();
    assert_eq!(k.step(&mut r), Err(Wet));
    k.drain(&mut r).unwrap();
    assert_eq!(trace, [Timer(40), ReaderDone, ReaderDone]);
}
#[test]
fn stable_priority() {
    let mut k = Monitor::new();
    for e in [ReaderDone, Dry, Wet, Dry] {
        k.post(e).unwrap()
    }
    let mut trace = vec![];
    k.drain(&mut Reader {
        threshold: 40,
        observe: |e| trace.push(e),
    })
    .unwrap();
    assert_eq!(trace, [Dry, Wet, Dry, ReaderDone]);
}
#[test]
fn cooperative_priority_defers_until_completion() {
    let mut k = Kernel::<Event, Highest, Cooperative, 3>::new();
    let mut trace = vec![];
    for e in [ReaderDone, ReaderDone, Wet] {
        k.post(e).unwrap()
    }
    k.drain(&mut Reader {
        threshold: 40,
        observe: |e| trace.push(e),
    })
    .unwrap();
    assert_eq!(trace, [ReaderDone, Wet, ReaderDone]);
}
