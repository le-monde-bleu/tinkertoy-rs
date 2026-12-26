#![forbid(unsafe_code)]
#![cfg(test)]
#[path = "../../../../systems/lifecycle/src/app.rs"]
mod app;
#[path = "../../../../systems/common/assembly.rs"]
mod assembly;
#[path = "../../../../components/bounded.rs"]
mod bounded;
fn invoke(_: u8, _: u32) -> u32 {
    unreachable!()
}
fn write(_: &[u8]) {
    unreachable!()
}
fn idle() -> ! {
    unreachable!()
}
#[test]
fn bounded_levels() {
    use tinkertoy_rs::scheduler::Ready;
    for retain in [true, false] {
        let mut q = bounded::Sparse::<4>::new(retain);
        for _ in 0..6 {
            for (id, l) in [0, 2, 0, 2].into_iter().enumerate() {
                q.push(l, id, |_, _, _| false)
            }
            for (l, id) in [(2, 1), (2, 3), (0, 0), (0, 2)] {
                assert_eq!(q.top(), Some((l, id)));
                q.remove(l, id)
            }
            assert_eq!(q.top(), None);
        }
    }
}
