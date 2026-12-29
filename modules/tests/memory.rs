#![forbid(unsafe_code)]
use tt_modules::memory::{heap::Heap, *};

// Byte-level oracle: no links, bitmap word operations or buddy tree.
fn replay<B: Book>(book: B, kind: &str) {
    let alloc = Allocator::<_, Constant<8>>::new(book);
    let mut occupied = [false; 256];
    let mut live = Vec::<Block<'_, B>>::new();
    let mut seed = 73u32;
    for step in 0..160 {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        if step % 3 == 2 && !live.is_empty() {
            let b = live.swap_remove(seed as usize % live.len());
            let span = b.offset()..b.offset() + b.size();
            assert!(occupied[span.clone()].iter().all(|x| *x));
            assert!(alloc.free(b).is_ok());
            occupied[span].fill(false);
            continue;
        }
        let n = if kind == "pool" {
            8
        } else {
            [1, 8, 9, 17, 32, 63, 65, 127, 256][(seed >> 16) as usize % 9]
        };
        let mut len = (n + 7) / 8 * 8usize;
        let stride = if kind == "buddy" {
            len = len.next_power_of_two();
            len
        } else {
            8
        };
        let first = (0..=256 - len)
            .step_by(stride)
            .find(|&i| !occupied[i..i + len].contains(&true));
        let result = alloc.allocate(n);
        assert_eq!(result.is_some(), first.is_some(), "{kind} step {step}");
        if let Some(b) = result {
            let i = b.offset();
            assert_eq!(i % stride, 0);
            if kind != "buddy" {
                assert_eq!(Some(i), first);
            }
            assert_eq!(b.size(), len);
            assert!(!occupied[i..i + len].contains(&true));
            occupied[i..i + len].fill(true);
            live.push(b);
        }
    }
    drop(live);
    let all: Vec<_> = (0..32).map(|_| alloc.allocate(8).unwrap()).collect();
    assert!(alloc.allocate(8).is_none());
    drop(all);
    if kind != "pool" {
        assert_eq!(alloc.allocate(256).unwrap().offset(), 0);
    }
}
#[test]
fn interval_oracle() {
    replay(Fixed::<8>::new(32), "pool");
    replay(Fast::<8>::new(32), "pool");
    replay(FreeList::<32>::new(256), "list");
    replay(Buddy::<8>::new(8, 32), "buddy");
}

#[test]
fn exhaustion_and_coalescing() {
    fn regression<B: Book>(book: B) {
        let a = Allocator::<_, Exact>::new(book);
        let x = a.allocate(128).unwrap();
        let y = a.allocate(128).unwrap();
        assert_eq!((x.offset(), y.offset()), (0, 128));
        assert!(a.allocate(64).is_none());
        drop(x);
        let z = a.allocate(64).unwrap();
        assert_eq!(z.offset(), 0);
        drop(y);
        drop(z);
        assert_eq!(a.allocate(256).unwrap().size(), 256);
    }
    regression(FreeList::<4>::new(256));
    regression(Buddy::<1>::new(64, 4));
    let fixed = Allocator::<_, Exact>::new(Bounded::<128, true>::new(2));
    let pair = [fixed.allocate(128).unwrap(), fixed.allocate(128).unwrap()];
    assert!(fixed.allocate(64).is_none());
    drop(pair);
    assert_eq!(fixed.allocate(64).unwrap().size(), 128);
}

#[test]
fn aligners_and_bitmap_tail() {
    fn sizes<A: Aligner>() -> [usize; 2] {
        let a = Allocator::<_, A>::new(FreeList::<2>::new(80));
        let x = a.allocate(17).unwrap();
        let y = a.allocate(17).unwrap();
        [x.size(), y.offset()]
    }
    assert_eq!(sizes::<Exact>(), [17, 17]);
    assert_eq!(sizes::<Constant<8>>(), [24, 24]);
    assert_eq!(sizes::<PowerOfTwo>(), [32, 32]);
    assert_eq!(Constant::<8>::size(0), None);
    assert_eq!(PowerOfTwo::size(0), None);
    assert_eq!(Constant::<8>::size(usize::MAX), None);
    assert_eq!(PowerOfTwo::size(usize::MAX), None);
    let a = Allocator::<_, Exact>::new(Fast::<8, 2>::new(33));
    assert!(a.allocate(0).is_none() && a.allocate(7).is_none());
    let mut live: Vec<_> = (0..33).map(|_| a.allocate(8).unwrap()).collect();
    assert!(a.allocate(8).is_none());
    drop(live.pop());
    assert_eq!(a.allocate(8).unwrap().offset(), 256);
}

#[test]
fn reject_other_owner_with_identical_extent() {
    let make = || Allocator::<_, Exact>::new(Fixed::<32>::new(1));
    let (a, b) = (make(), make());
    let x = a.allocate(32).unwrap();
    let y = b.allocate(32).unwrap();
    assert_eq!(x.offset(), y.offset());
    let x = b.free(x).err().unwrap();
    assert!(a.allocate(32).is_none() && b.allocate(32).is_none());
    assert!(a.free(x).is_ok() && b.free(y).is_ok());
    assert!(a.allocate(32).is_some() && b.allocate(32).is_some());
}

#[test]
fn embedded_headers_and_data() {
    let mut data = [0u8; 256];
    let mut other = [0u8; 256];
    let mut h = Heap::<Constant<8>>::new(&mut data).unwrap();
    let mut foreign = Heap::<Constant<8>>::new(&mut other).unwrap();
    let x = h.allocate(17).unwrap();
    let y = h.allocate(64).unwrap();
    let z = h.allocate(32).unwrap();
    assert_eq!(x.offset(), 16);
    h.bytes(&y).unwrap().fill(0x5a);
    assert!(foreign.bytes(&y).is_none());
    let y = foreign.free(y).unwrap_err();
    assert!(h.allocate(usize::MAX).is_none());
    h.free(z).unwrap();
    h.free(x).unwrap();
    assert_eq!(h.bytes(&y).unwrap(), &[0x5a; 64]);
    h.free(y).unwrap();
    let full = h.allocate(240).unwrap();
    assert!(h.allocate(1).is_none());
    assert_eq!(h.bytes(&full).unwrap().len(), 240);
    h.free(full).unwrap();
}

// A transient refusal must not silently consume a live guard.
#[test]
fn failed_put_returns_the_original_block() {
    struct Busy(bool, Fixed<8>);
    impl Book for Busy {
        fn take(&mut self, n: usize) -> Option<Extent> {
            self.1.take(n)
        }
        fn put(&mut self, e: Extent) -> Result<(), Extent> {
            if core::mem::take(&mut self.0) {
                Err(e)
            } else {
                self.1.put(e)
            }
        }
    }
    let a = Allocator::<_, Exact>::new(Busy(true, Fixed::new(1)));
    let x = a.allocate(8).unwrap();
    let x = a.free(x).err().unwrap();
    assert!(a.allocate(8).is_none());
    assert!(a.free(x).is_ok());
    assert!(a.allocate(8).is_some());
}

#[test]
fn const_pool_masks_unused_words() {
    const POOL: Fast<8, 3> = Fast::new(33);
    let mut p = POOL;
    for i in 0..33 {
        assert_eq!(p.take(8).unwrap().start, i * 8);
    }
    assert!(p.take(8).is_none());
    assert!(Fast::<8, 0>::new(0).take(8).is_none());
}
