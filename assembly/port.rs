//! Single-core machine boundary. The image chooses P, never an address or a saved frame.
use super::*;
use core::mem::MaybeUninit;
#[cfg(tt_board_arm)]
#[path = "arm.rs"]
mod hw;
#[cfg(tt_board_ia32)]
#[path = "ia32.rs"]
mod hw;

/// The macro contributes only typed static storage and two assembly ABI shims.
/// They are trusted glue even when invoked from an otherwise safe image.
#[macro_export]
macro_rules! install {
    ($policy:ty,$count:expr) => {
        mod machine {
            const N: usize = $count;
            type Runtime = $crate::Machine<$policy, N, { <$policy as $crate::Policy<N>>::DEPTH }>;
            #[cfg_attr(target_arch = "arm", link_section = ".stacks")]
            static mut STACKS: core::mem::MaybeUninit<$crate::Arena<{ Runtime::BYTES }>> =
                core::mem::MaybeUninit::uninit();
            static mut STATE: core::mem::MaybeUninit<Runtime> = core::mem::MaybeUninit::uninit();
            #[cfg_attr(target_arch = "arm", export_name = "boot")]
            #[cfg_attr(target_arch = "x86", export_name = "setup")]
            unsafe extern "C" fn initialize() -> usize {
                // SAFETY: reset only, interrupts masked or serialized by SVC.
                unsafe {
                    Runtime::initialize(
                        core::ptr::addr_of_mut!(STATE),
                        core::ptr::addr_of_mut!(STACKS),
                    )
                }
            }
            #[cfg_attr(target_arch = "arm", export_name = "handle")]
            #[cfg_attr(target_arch = "x86", export_name = "route")]
            unsafe extern "C" fn interrupt(sp: usize, vector: u32) -> usize {
                // SAFETY: the port serializes handlers after initialize.
                unsafe {
                    Runtime::interrupt(
                        core::ptr::addr_of_mut!(STATE),
                        core::ptr::addr_of_mut!(STACKS),
                        sp,
                        vector,
                    )
                }
            }
        }
    };
}
#[cfg_attr(target_arch = "arm", repr(align(8)))]
#[cfg_attr(target_arch = "x86", repr(align(16)))]
#[doc(hidden)]
pub struct Arena<const B: usize>([u8; B]);

impl Device {
    pub fn current(&self) -> usize {
        hw::service(7, [0; 3]) as usize
    }
    pub fn call(&mut self, id: u8, arg: u32) -> u32 {
        if id < 16 {
            return u32::MAX;
        }
        hw::service(id as u32, [arg as usize, 0, 0])
    }
}
impl Console for Device {
    fn fail(&self) -> ! {
        hw::fatal()
    }
    fn send(&mut self, byte: u8) {
        let bytes = [byte];
        require(hw::service(4, [bytes.as_ptr() as usize, 1, 0]) == 1);
    }
    fn poll(&mut self) -> Option<Event> {
        match hw::service(6, [0; 3]) {
            n @ 0..=255 => Some(Event::Byte(n as u8)),
            256 => Some(Event::Tick),
            258 => Some(Event::Overrun),
            257 => None,
            _ => hw::fatal(),
        }
    }
    fn yield_now(&mut self) {
        if self.pair {
            pass()
        }
    }
}
/// Service arguments are scalars. Reserved port services cannot be requested.
pub fn invoke(id: u8, value: u32) -> u32 {
    require(id >= 16);
    hw::service(id as u32, [value as usize, 0, 0])
}
pub fn write(bytes: &[u8]) {
    // The ABI accepts only stack-backed slices, never an arbitrary user address.
    for chunk in bytes.chunks(32) {
        let mut local = [0u8; 32];
        local[..chunk.len()].copy_from_slice(chunk);
        require(hw::service(4, [local.as_ptr() as usize, chunk.len(), 0]) == chunk.len() as u32);
    }
}
pub fn wait() {
    hw::wait()
}
pub fn pass() {
    require(hw::service(2, [0; 3]) == 0)
}
#[inline(always)]
fn require(ok: bool) {
    if !ok {
        hw::fatal()
    }
}

#[doc(hidden)]
pub struct Machine<P, const N: usize, const D: usize> {
    parents: Parents<D>,
    policy: P,
    frames: Frames<N>,
    tick_pending: bool,
    byte: Option<u8>,
    overflow: bool,
}
impl<P: Policy<N>, const N: usize, const D: usize> Machine<P, N, D> {
    const LAYOUT: Layout<N> = Layout::new(P::STACKS);
    pub const BYTES: usize = Self::LAYOUT.bytes();
    extern "C" fn run() -> ! {
        hw::ready();
        P::main(Device { pair: N == 2 })
    }
    extern "C" fn worker() -> ! {
        P::worker(Device { pair: N == 2 })
    }
    /// # Safety
    /// Called once from reset with disjoint static storage, before enabling IRQs.
    pub unsafe fn initialize<const B: usize>(
        state: *mut MaybeUninit<Self>,
        arena: *mut MaybeUninit<Arena<B>>,
    ) -> usize {
        const { assert!(B == Self::BYTES) };
        #[cfg(tt_board_ia32)]
        unsafe {
            hw::configure()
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
                Self::worker as usize
            };
            // SAFETY: layout checked at const eval, each new stack initialized exactly once.
            unsafe { hw::frame(top, entry, Self::LAYOUT.window(base, id)) }
        });
        let first = saved[0];
        let value = Self {
            policy: P::boot(),
            parents: Parents([0; D]),
            frames: Frames { current: 0, saved },
            tick_pending: false,
            byte: None,
            overflow: false,
        };
        unsafe { state.write(MaybeUninit::new(value)) };
        hw::enable(P::RX, P::TIMER);
        P::greet(base as u32, hw::write);
        first
    }
    /// # Safety
    /// Same initialized storage as reset. Only serialized hardware entries,
    /// with a live frame on the interrupted task's stack, may call this.
    pub unsafe fn interrupt<const B: usize>(
        state: *mut MaybeUninit<Self>,
        arena: *mut MaybeUninit<Arena<B>>,
        sp: usize,
        vector: u32,
    ) -> usize {
        const { assert!(B == Self::BYTES) };
        let this = unsafe { (*state).assume_init_mut() };
        let base = arena as usize + GAP;
        let current = this.frames.current;
        let region = Self::LAYOUT.window(base, current);
        require(region.frame(sp));
        // SAFETY: validated frame of the interrupted task, only the numeric position is observed.
        let Some((request, arg)) = (unsafe { hw::decode(region, sp, vector) }) else {
            return sp;
        };
        if P::DIRECT {
            let ctx = Context {
                current,
                sp,
                offset: sp - region.base,
                read: hw::read_byte,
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
                            && this.frames.saved[slot] != 0,
                    );
                    this.frames.saved[slot] = 0;
                    (next, Some(0))
                }
                Action::Restart { slot, next, result } => {
                    require(this.frames.dormant(slot) && next < N && this.parents.empty());
                    let top = base + Self::LAYOUT.0[slot] - GAP;
                    // SAFETY: policy quiesced the previous instance before reuse.
                    this.frames.saved[slot] = unsafe {
                        hw::frame(top, Self::worker as usize, Self::LAYOUT.window(base, slot))
                    };
                    (next, Some(result))
                }
            };
            let restore = this
                .frames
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
                this.frames.saved[current] = 0;
            }
            return restore;
        }
        let (next, result) = match request {
            Trap::Service(7) if P::CUSTOM => (current, current as u32),
            Trap::Service(6) if current == 0 => {
                let v = if core::mem::take(&mut this.overflow) {
                    this.byte = None;
                    258
                } else if let Some(b) = this.byte.take() {
                    b as u32
                } else if core::mem::take(&mut this.tick_pending) {
                    256
                } else {
                    257
                };
                (current, v)
            }
            Trap::Service(16..=255 | 2) => this.policy.dispatch(current, request, arg),
            Trap::Service(_) => (current, u32::MAX),
            Trap::Tick => {
                this.tick_pending = P::TIMER;
                this.policy.dispatch(current, request, 0)
            }
            Trap::Receive => {
                while let Some(b) = hw::read_byte() {
                    if this.byte.is_some() {
                        this.overflow = true
                    } else {
                        this.byte = Some(b)
                    }
                }
                this.policy.dispatch(current, request, 0)
            }
        };
        let restore = this
            .frames
            .select(sp, next, |id, p| {
                Self::LAYOUT
                    .window::<{ hw::F }, { hw::ALIGN }>(base, id)
                    .frame(p)
            })
            .unwrap_or_else(|| hw::fatal());
        // SAFETY: write the scalar result only to the original checked frame.
        unsafe { hw::finish(sp, request, result) };
        restore
    }
}
