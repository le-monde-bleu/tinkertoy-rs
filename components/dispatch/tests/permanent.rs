//! Host-side checks for the fixed task geometry and projected ready set.
#![forbid(unsafe_code)]
use tinkertoy_rs::{
    heap::{Heap, HEADER},
    memory::Constant,
    port::Stack,
    task::Frame,
};
use tt_dispatch::{Action::*, Request::*, *};

#[test]
fn permanent_stack_windows() {
    const SIZE: usize = 1024;
    const STRIDE: usize = SIZE + HEADER;
    const FRAME: usize = core::mem::size_of::<Frame>();
    type Window = Stack<SIZE, FRAME, 8>;
    for count in 1..=2 {
        let mut arena = [0; 2 * STRIDE];
        let mut old = Heap::<Constant<8>>::new(&mut arena[..count * STRIDE]).unwrap();
        for id in 0..count {
            let offset = HEADER + id * STRIDE;
            assert_eq!(old.allocate_fixed::<SIZE>().unwrap().offset(), offset);
            let window = Window::new(offset);
            let top = (id + 1) * STRIDE;
            assert_eq!(top, offset + SIZE);
            for sp in 0..=count * STRIDE {
                assert_eq!(
                    window.frame(sp),
                    (offset..=top - FRAME).contains(&sp) && sp % 8 == 0
                );
            }
            assert!(window.payload(offset, offset + FRAME, SIZE - FRAME));
            assert!(!window.payload(offset, top, 1));
            assert!(!window.payload(offset, offset + FRAME - 1, 1));
            assert!(!window.payload(offset, top, usize::MAX));
        }
        assert!(old.allocate_fixed::<SIZE>().is_none());
    }
}

struct Probe;
impl Mapper<Context> for Probe {
    type Next = usize;
    fn route(&mut self, _: Request, c: &mut Context) -> usize {
        c.reply(c.peer().map_or(2, |id| id as u32));
        c.argument(0).unwrap() as usize
    }
}
impl Injector<Probe, usize> for Probe {
    fn inject(&mut self, _: &mut Probe, _: usize, _: &mut usize) {}
}
impl System for Probe {
    type Map = Probe;
    type Hook = Probe;
    const WORKER: Option<fn(&mut dyn Services) -> !> = Some(|_| panic!());
    const TABLE: &'static [Binding] = &[
        Binding(Service(16), 3, Local),
        Binding(Service(17), 3, WakePeer),
        Binding(Service(18), 3, Choose),
        Binding(Service(255), 3, Park),
    ];
    fn init() -> (Probe, Probe) {
        (Probe, Probe)
    }
    fn start(_: &mut impl Input) -> ! {
        panic!()
    }
}

fn state(mask: u8) -> Router<Probe> {
    let mut r = Router::<Probe>::boot();
    if mask != 1 {
        assert_eq!(r.dispatch(0, Service(17), 0), (0, 1))
    }
    if mask == 2 {
        assert_eq!(r.dispatch(0, Service(255), 1), (1, 1))
    }
    r
}

#[test]
fn projected_ready_matrix() {
    for mask in 1u8..=3 {
        for caller in 0usize..=1 {
            for code in [16, 17, 18, 255] {
                for next in 0..=2 {
                    let mut r = state(mask);
                    let peer = caller ^ 1;
                    let mut ready = [mask & 1 != 0, mask & 2 != 0];
                    let mut legal = ready[caller];
                    match code {
                        16 => legal &= caller == next,
                        17 => {
                            legal &= !ready[peer];
                            ready[peer] = true;
                        }
                        255 => {
                            legal &= ready[peer];
                            ready[caller] = false;
                        }
                        _ => {}
                    }
                    legal &= ready.get(next) == Some(&true);
                    let expected = if legal {
                        (next, if ready[peer] { peer as u32 } else { 2 })
                    } else {
                        ready = [mask & 1 != 0, mask & 2 != 0];
                        (caller, DENIED)
                    };
                    assert_eq!(r.dispatch(caller, Service(code), next as u32), expected);
                    // Read both bits back using only public, non-mutating routes.
                    for i in 0..2 {
                        assert_eq!(r.dispatch(i, Service(16), i as u32).1 != DENIED, ready[i]);
                    }
                }
            }
        }
    }
}

#[test]
fn sparse_namespace() {
    let mut r = state(3);
    for code in 0..=255 {
        if !matches!(code, 16..=18 | 255) {
            assert_eq!(r.dispatch(0, Service(code), 0), (0, DENIED));
        }
    }
    assert_eq!(r.dispatch(0, Service(255), 1), (1, 1));
}
