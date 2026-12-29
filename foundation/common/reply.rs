//! Synchronous reply half of service 4. A send length cannot set bit 31.
use super::{Policy, Window};

pub(super) const READ: usize = 1 << 31;

/// None leaves the ordinary send path in control. Without a provider the
/// tagged size fails its payload check (task windows are at most 64 KiB).
///
/// # Safety
/// For a tagged request passing the window check, dst must be the exclusive
/// stack buffer of read_exact, live until trap return. Neither the policy
/// nor a scalar invocation can choose this pointer or request a tagged copy.
#[inline(always)]
pub(super) unsafe fn copy_reply<S: Policy, const F: usize, const A: usize>(
    w: Window<F, A>,
    sp: usize,
    dst: *mut u8,
    size: usize,
    policy: &S,
    current: usize,
) -> Option<u32> {
    let provide = S::REPLY?;
    let len = size.checked_sub(READ)?;
    if len == 0 || len > 32 || !w.payload(sp, dst as usize, len) {
        return Some(u32::MAX);
    }
    let Some(bytes) = provide(policy, current) else {
        return Some(u32::MAX);
    };
    if bytes.len() != len {
        return Some(u32::MAX);
    }
    // SAFETY: exact checked extent and exclusive destination, disjoint
    // from the borrowed policy state. No address is retained after return.
    unsafe { core::ptr::copy_nonoverlapping(bytes.as_ptr(), dst, len) };
    Some(len as u32)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Action, Context, Trap};

    struct Source;
    impl Policy for Source {
        const REPLY: Option<crate::ReplySource<Self>> =
            Some(|_, id| (id == 1).then_some(&[0xff; 32]));
        fn handle(&mut self, _: Context, _: Trap, _: u32) -> Action {
            unreachable!()
        }
    }

    #[test]
    fn only_exact_current_replies_change_the_buffer() {
        let mut stack = [0x5au8; 104];
        let p = stack.as_mut_ptr();
        let sp = p as usize;
        let w = Window::<64, 1>::new(sp, stack.len());
        let mut call = |offset, size, id| {
            // SAFETY: fresh, exclusive borrow for each call. Invalid
            // windows must be rejected before any access.
            let dst = stack.as_mut_ptr().wrapping_add(offset);
            unsafe { copy_reply(w, sp, dst, size, &Source, id) }
        };
        assert_eq!(call(68, 32, 1), None);
        for (off, n, id) in [
            (68, 32, 2),
            (68, 0, 1),
            (68, 31, 1),
            (68, 33, 1),
            (63, 32, 1),
            (73, 32, 1),
        ] {
            assert_eq!(call(off, READ | n, id), Some(u32::MAX));
        }
        assert_eq!(stack, [0x5a; 104]);
        // SAFETY: 32 writable bytes with guards on both sides.
        let dst = stack.as_mut_ptr().wrapping_add(68);
        assert_eq!(
            unsafe { copy_reply(w, sp, dst, READ | 32, &Source, 1) },
            Some(32)
        );
        assert_eq!(stack[..68], [0x5a; 68]);
        assert_eq!(stack[68..100], [0xff; 32]);
        assert_eq!(stack[100..], [0x5a; 4]);
    }
}
