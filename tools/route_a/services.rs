#![cfg_attr(target_os = "none", no_std, no_main)]
#![allow(dead_code)]
mod sampler;
use sampler::*;
include!(env!("ROUTE_TYPES"));

fn create() -> App {
    core::array::from_fn(|_| Endpoint::new())
}
fn finish(s: &mut Endpoint) {
    for _ in 0..STEPS {
        s.tick();
    }
}
fn cross(app: &mut [Endpoint]) -> bool {
    let (left, right) = app.split_at_mut(1);
    left[0].forward_to(&mut right[0])
}

#[cfg(not(target_os = "none"))]
fn main() {
    let mut app = create();
    let s = &mut app[0];
    assert!(s.start(11));
    finish(s);
    s.cancel();
    assert!(s.start(22));
    assert!(!s.deliver());
    assert_eq!(s.state(), (0, None));
    finish(s);
    assert!(s.deliver());
    assert_eq!(s.state(), (1, Some(22)));
    assert!(s.start(33));
    finish(s);
    s.restart();
    assert!(s.start(44));
    assert!(!s.deliver());
    finish(s);
    assert!(s.deliver());
    assert_eq!(s.state(), (1, Some(44)));
    if app.len() > 1 {
        let mut shared = [Endpoint::new(), Endpoint::new()];
        assert!(shared[0].start(55) && shared[1].start(66));
        finish(&mut shared[0]);
        assert!(!cross(&mut shared), "wrong owner");
        assert_eq!(shared[1].state(), (0, None));
        finish(&mut shared[1]);
        assert!(shared[1].deliver());
        assert_eq!(shared[1].state(), (1, Some(66)));
        // Wrong destination discards the packet. Recover the sender via timeout.
        shared[0].cancel();
        assert!(shared[0].start(77));
        finish(&mut shared[0]);
        assert!(shared[0].deliver());
        assert_eq!(shared[0].state(), (1, Some(77)));
    }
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
pub static OBJECT_BYTES: u32 = core::mem::size_of::<App>() as u32;
#[cfg(target_os = "none")]
#[no_mangle]
pub extern "C" fn probe(mut input: u32) -> usize {
    use core::hint::black_box;
    let mut app = create();
    black_box(&OBJECT_BYTES);
    let mut sum = 0usize;
    for _ in 0..16 {
        let idx = ((input >> 4) as usize) % app.len();
        let result = match black_box(input) & 7 {
            0 => app[idx].start((input >> 8) as u8) as u8,
            1 => app[idx].tick() as u8,
            2 => app[idx].cancel(),
            3 => app[idx].restart(),
            4 if app.len() > 1 => cross(&mut app) as u8,
            _ => app[idx].deliver() as u8,
        };
        sum = sum.wrapping_add(black_box((result, app[idx].state())).0 as usize);
        input = input.rotate_right(3);
    }
    black_box(&app);
    sum
}
