//! Fixed 64-byte slots, preallocated state. No actual memory dereferences.
#![no_std]
#![no_main]
use core::mem::{size_of, MaybeUninit};
use tinkertoy_rs::memory::{Block, Book, FreeList};
use tt_resource_guards::CheckedBook;
const S: usize = 64;
const NONE: usize = usize::MAX;
trait Slots: Sized {
    fn new() -> Self;
    fn take(&mut self) -> usize;
    fn put(&mut self, i: usize) -> bool;
}
// Keep the actual ownership tokens; the same lifecycle applies to both R36 books.
struct Held<B, const N: usize>(B, [Option<Block>; N]);
trait Init {
    fn book() -> Self;
}
impl<const N: usize> Init for FreeList<N> {
    fn book() -> Self {
        Self::new(N * S)
    }
}
impl<const N: usize> Init for CheckedBook<FreeList<N>, N> {
    fn book() -> Self {
        Self::new(FreeList::book(), N * S, 8)
    }
}
impl<B: Book + Init, const N: usize> Slots for Held<B, N> {
    fn new() -> Self {
        Self(B::book(), [const { None }; N])
    }
    fn take(&mut self) -> usize {
        let Some(b) = self.0.take(S) else { return NONE };
        let i = b.offset() / S;
        assert!(b.offset() % S == 0 && b.size() == S && self.1[i].is_none());
        self.1[i] = Some(b);
        i
    }
    fn put(&mut self, i: usize) -> bool {
        self.1
            .get_mut(i)
            .and_then(Option::take)
            .is_some_and(|b| self.0.put(b).is_ok())
    }
}
struct Central<const N: usize>([Option<(usize, usize)>; N]);
impl<const N: usize> Slots for Central<N> {
    fn new() -> Self {
        Self([None; N])
    }
    fn take(&mut self) -> usize {
        let Some(i) = self.0.iter().position(Option::is_none) else {
            return NONE;
        };
        self.0[i] = Some((i * S, S));
        i
    }
    fn put(&mut self, i: usize) -> bool {
        self.0.get_mut(i).and_then(Option::take).is_some()
    }
}
struct Fixed<const N: usize>([bool; N]);
impl<const N: usize> Slots for Fixed<N> {
    fn new() -> Self {
        Self([false; N])
    }
    fn take(&mut self) -> usize {
        let Some(i) = self.0.iter().position(|v| !*v) else {
            return NONE;
        };
        self.0[i] = true;
        i
    }
    fn put(&mut self, i: usize) -> bool {
        self.0
            .get_mut(i)
            .is_some_and(|v| core::mem::replace(v, false))
    }
}
struct Bits<const N: usize>(u16);
impl<const N: usize> Slots for Bits<N> {
    fn new() -> Self {
        assert!(N <= 16);
        Self(0)
    }
    fn take(&mut self) -> usize {
        let i = self.0.trailing_ones() as usize;
        if i >= N {
            return NONE;
        }
        self.0 |= 1 << i;
        i
    }
    fn put(&mut self, i: usize) -> bool {
        if i >= N || self.0 & (1 << i) == 0 {
            return false;
        }
        self.0 &= !(1 << i);
        true
    }
}
// Fixed-slot model. A release is a request. An independent detach event
// must follow it before committing reuse. No CPU transition is simulated.
struct Guard<T, const N: usize> {
    book: T,
    generation: [u8; N],
    active: u16,
    retiring: u16,
}
impl<T: Slots, const N: usize> Slots for Guard<T, N> {
    fn new() -> Self {
        Self {
            book: T::new(),
            generation: [0; N],
            active: 0,
            retiring: 0,
        }
    }
    fn take(&mut self) -> usize {
        let i = self.book.take();
        if i == NONE {
            return NONE;
        }
        if self.generation[i] == 255 {
            assert!(self.book.put(i));
            return NONE;
        }
        self.generation[i] += 1;
        self.active |= 1 << i;
        (self.generation[i] as usize) * 256 + i
    }
    fn put(&mut self, arg: usize) -> bool {
        let i = arg & 255;
        if i >= N
            || arg >> 17 != 0
            || self.generation[i] == 0
            || self.generation[i] as usize != (arg >> 8) & 255
        {
            return false;
        }
        let bit = 1u16 << i;
        if arg & 65536 == 0 {
            if self.retiring & bit != 0 || self.active & bit == 0 {
                return false;
            }
            self.retiring |= bit;
        } else {
            if self.retiring & bit == 0 || !self.book.put(i) {
                return false;
            }
            self.retiring &= !bit;
            self.active &= !bit;
        }
        true
    }
}
// Hand-written centralized control. Two bit planes are the only occupancy
// record. 0xff generations are sealed after their final use.
struct Compact<const N: usize> {
    generation: [u8; N],
    active: u16,
    retiring: u16,
}
impl<const N: usize> Slots for Compact<N> {
    fn new() -> Self {
        Self {
            generation: [0; N],
            active: 0,
            retiring: 0,
        }
    }
    fn take(&mut self) -> usize {
        let i = self.active.trailing_ones() as usize;
        if i >= N {
            return NONE;
        }
        if self.generation[i] == 255 {
            return NONE;
        }
        self.active |= 1 << i;
        self.generation[i] += 1;
        i + 256 * self.generation[i] as usize
    }
    fn put(&mut self, arg: usize) -> bool {
        let i = arg & 255;
        if i >= N
            || arg >> 17 != 0
            || self.generation[i] == 0
            || self.generation[i] as usize != (arg >> 8) & 255
        {
            return false;
        }
        let bit = 1u16 << i;
        if self.active & bit == 0 {
            return false;
        }
        if arg & 65536 == 0 {
            if self.retiring & bit != 0 {
                return false;
            }
            self.retiring |= bit;
        } else {
            if self.retiring & bit == 0 {
                return false;
            }
            self.retiring &= !bit;
            self.active &= !bit;
        }
        true
    }
}
fn op<T: Slots>(slot: &mut MaybeUninit<T>, cmd: usize, arg: usize) -> usize {
    if cmd == 0 {
        slot.write(T::new());
        return size_of::<T>();
    }
    // SAFETY: private emulator harness always initializes the matching slot first.
    let state = unsafe { slot.assume_init_mut() };
    if cmd == 1 {
        state.take()
    } else {
        state.put(arg) as usize
    }
}
macro_rules! expose {
    ($name:ident,$t:ty) => {
        #[no_mangle]
        extern "C" fn $name(p: &mut MaybeUninit<$t>, cmd: usize, arg: usize) -> usize {
            op(p, cmd, arg)
        }
    };
}
include!("bindings.rs");
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop()
    }
}
