//! Single-core machine boundary. The image chooses P, never an address or a saved frame.
use super::*;
use core::mem::MaybeUninit;
#[cfg(tt_board_arm)]
#[path = "../arm/mod.rs"]
mod hw;
#[cfg(tt_board_ia32)]
#[path = "../ia32/mod.rs"]
mod hw;

/// Force code generation for one concrete driver. No application-side ABI shim.
#[macro_export]
macro_rules! install {
    ($policy:ty) => {
        $crate::install!($policy, <$policy>::STACKS.len());
    };
    ($policy:ty,$count:expr) => {
        mod machine {
            use $crate::Config;
            type Driver = $policy;
            const N: usize = $count;
            const D: usize = <Driver as Config<N>>::DEPTH;
            #[used]
            static INSTALL: fn() = $crate::bind::<Driver, N, D, { (N > 1) as usize }>;
        }
    };
}

/// Monomorphization supplies sizes and function symbols to the assembler.
/// The linker discards the unused function itself. No registration at runtime.
#[doc(hidden)]
#[inline(never)]
pub fn bind<P: Startup<N>, const N: usize, const D: usize, const K: usize>() {
    const {
        assert!(D == P::DEPTH && K == (N > 1) as usize);
    }
    // The entry assembly passes the two base addresses in ABI argument order.
    // SAFETY: directives only. Reserve exactly one aligned pair of objects.
    // Explicit ELF sizes also allow checking layout independently after link.
    unsafe {
        core::arch::asm!(
            ".ifdef tt_boot", ".error \"multiple installed drivers\"", ".endif",
            ".global tt_boot, tt_trap, tt_state, tt_stacks",
            ".set tt_boot, {boot}",
            ".set tt_trap, {trap}",
            ".pushsection .bss.tt_state,\"aw\",%nobits",
            ".balign {align}",
            ".set tt_state, .",
            ".space {state}",
            ".size tt_state, {state}",
            ".popsection",
            ".pushsection .stacks,\"aw\",%nobits",
            ".balign {stack_align}",
            ".set tt_stacks, .",
            ".space {bytes}",
            ".size tt_stacks, {bytes}",
            ".popsection",
            boot = sym Machine::<P,N,D,K>::initialize,
            trap = sym Machine::<P,N,D,K>::interrupt,
            align=const core::mem::align_of::<Machine<P,N,D,K>>(),
            state=const core::mem::size_of::<Machine<P,N,D,K>>(),
            stack_align = const if cfg!(target_arch="arm"){8}else{16},
            bytes = const Machine::<P,N,D,K>::LAYOUT.bytes(),
            options(nomem,nostack,preserves_flags)
        )
    }
}
impl Device {
    pub fn call(&mut self, id: u8, arg: u32) -> u32 {
        if id < 16 {
            return u32::MAX;
        }
        hw::service(id as u32, [arg as usize, 0, 0])
    }
}
/// Service arguments are scalars. Reserved port services cannot be requested.
pub fn invoke(id: u8, value: u32) -> u32 {
    require(id >= 16);
    hw::service(id as u32, [value as usize, 0, 0])
}
/// Arrays of 1..=32 bytes use an exact stack buffer. Slices and larger
/// arrays use bounded chunks. Empty inputs issue no service call.
pub fn write(bytes: &(impl Output + ?Sized)) {
    bytes.send()
}
// The port module is private. Only these two representations can dispatch.
pub trait Output {
    fn send(&self);
}
impl Output for [u8] {
    fn send(&self) {
        write_chunks::<32>(self)
    }
}
impl<const N: usize> Output for [u8; N] {
    fn send(&self) {
        if N > 0 && N <= 32 {
            write_chunks::<N>(self)
        } else {
            write(&self[..])
        }
    }
}
#[inline(always)]
fn write_chunks<const N: usize>(bytes: &[u8]) {
    // The ABI accepts only stack-backed slices, never an arbitrary user address.
    for chunk in bytes.chunks(N) {
        let mut local = [0u8; N];
        local[..chunk.len()].copy_from_slice(chunk);
        require(hw::service(4, [local.as_ptr() as usize, chunk.len(), 0]) == chunk.len() as u32);
    }
}
pub fn wait() {
    hw::wait()
}
#[inline(always)]
fn require(ok: bool) {
    if !ok {
        hw::fatal()
    }
}

struct Machine<P: Startup<N>, const N: usize, const D: usize, const K: usize> {
    parents: Parents<D>,
    policy: P::State,
    frames: [Frames<N>; K],
}
impl<P: Startup<N>, const N: usize, const D: usize, const K: usize> Machine<P, N, D, K> {
    const LAYOUT: Layout<N> = {
        assert!(N <= 1 || P::WORKER.is_some(), "missing worker entry");
        assert!(D == 0 || N == 1, "nested frames require one slot");
        Layout::new(P::STACKS)
    };
    extern "C" fn run() -> ! {
        hw::ready();
        P::main(Device(()))
    }
    /// # Safety
    /// Called once from reset with disjoint static storage, before enabling IRQs.
    unsafe extern "C" fn initialize(state: *mut MaybeUninit<Self>, arena: *mut u8) -> usize {
        #[cfg(tt_board_ia32)]
        unsafe {
            hw::configure(P::RX, P::TIMER)
        };
        let base = arena as usize + GAP;
        let saved = core::array::from_fn(|id| {
            if P::DEFER_WORKERS && id != 0 {
                return 0;
            }
            let top = base + Self::LAYOUT.0[id] - GAP;
            let entry = if id == 0 {
                Self::run as usize
            } else {
                P::WORKER.unwrap() as usize
            };
            // SAFETY: layout checked at const eval, each new stack initialized exactly once.
            unsafe { hw::frame(top, entry, Self::LAYOUT.window(base, id)) }
        });
        let first = saved[0];
        let value = Self {
            policy: P::boot(),
            parents: Parents([0; D]),
            frames: core::array::from_fn(|_| Frames { current: 0, saved }),
        };
        unsafe { state.write(MaybeUninit::new(value)) };
        hw::enable(P::RX, P::TIMER);
        P::greet(base as u32, &mut hw::write);
        first
    }
    /// # Safety
    /// Same initialized storage as reset. Only serialized hardware entries,
    /// with a live frame on the interrupted task's stack, may call this.
    unsafe extern "C" fn interrupt(
        state: *mut MaybeUninit<Self>,
        arena: *mut u8,
        sp: usize,
        vector: u32,
    ) -> usize {
        let this = unsafe { (*state).assume_init_mut() };
        let base = arena as usize + GAP;
        // A single slot always resumes the live SP. Nested parents remain persistent.
        let mut single;
        let frames = if N == 1 {
            single = Frames {
                current: 0,
                saved: [0; N],
            };
            &mut single
        } else {
            &mut this.frames[0]
        };
        let current = frames.current;
        let region = Self::LAYOUT.window(base, current);
        require(region.frame(sp));
        // SAFETY: validated frame of the interrupted task, only the numeric position is observed.
        let Some((request, arg)) = (unsafe { hw::decode(region, sp, vector, P::RX, P::TIMER) })
        else {
            return sp;
        };

        let ctx = Context {
            current,
            window_start: region.base - base,
            offset: sp - region.base,
            read: &mut || if P::RX { hw::read_byte() } else { None },
        };
        let action = this.policy.handle(ctx, request, arg);
        let mut enter = |parent: usize, entry: Handler| {
            require(N == 1 && region.frame(parent) && this.parents.push(parent));
            // SAFETY: fresh nested frame lies strictly below the suspended frame.
            unsafe { hw::frame(parent, entry as usize, region) }
        };
        let (next, reply) = match action {
            Action::Enter(f) => {
                unsafe { hw::finish(sp, request, 0) };
                return enter(sp, f);
            }
            Action::Return(sibling) => {
                require(matches!(request, Trap::Service(_)));
                let parent = this.parents.pop().unwrap();
                require(parent > sp && region.frame(parent));
                if let Some(f) = sibling {
                    require(this.parents.push(parent));
                    // SAFETY: the outgoing handler and its frame are dead.
                    return unsafe { hw::frame(parent, f as usize, region) };
                }
                return parent;
            }
            Action::Run(next, v) => (next, Some(v)),
            Action::Retire(next) => {
                require(next != current && matches!(request, Trap::Service(_)));
                (next, None)
            }
            Action::Discard { slot, next } => {
                require(
                    slot != 0
                        && slot < N
                        && slot != current
                        && slot != next
                        && frames.saved[slot] != 0,
                );
                frames.saved[slot] = 0;
                this.policy.committed(FrameCommit {
                    slot,
                    saved: &mut frames.saved[slot],
                });
                (next, Some(0))
            }
            Action::Restart { slot, next, result } => {
                require(frames.dormant(slot) && next < N && this.parents.empty());
                let top = base + Self::LAYOUT.0[slot] - GAP;
                // SAFETY: policy quiesced the previous instance before reuse.
                frames.saved[slot] = unsafe {
                    hw::frame(
                        top,
                        P::WORKER.unwrap() as usize,
                        Self::LAYOUT.window(base, slot),
                    )
                };
                this.policy.committed(FrameCommit {
                    slot,
                    saved: &mut frames.saved[slot],
                });
                (next, Some(result))
            }
        };
        let restore = frames
            .select(sp, next, |id, p| {
                Self::LAYOUT
                    .window::<{ hw::F }, { hw::ALIGN }>(base, id)
                    .frame(p)
            })
            .unwrap_or_else(|| hw::fatal());
        if let Some(v) = reply {
            // SAFETY: only live callers receive a reply.
            unsafe { hw::finish(sp, request, v) }
        } else {
            frames.saved[current] = 0;
            this.policy.committed(FrameCommit {
                slot: current,
                saved: &mut frames.saved[current],
            });
        }
        restore
    }
}
