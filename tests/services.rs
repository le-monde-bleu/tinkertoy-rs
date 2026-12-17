use tinkertoy_rs::{controller::*, memory::*, overlay::FastList, task::*};

#[test]
fn create_block_preempt_terminate_reuse() {
    let mut c =
        Controller::<_, Constant<8>, 2, 4, true>::new(Allocator::new(FreeList::<2>::new(128)), 2);
    assert_eq!(c.create(128, 2, |_| None), Err(Failure::InvalidEntry));
    assert_eq!(c.create(64, 1, |b| Some(b.offset())), Ok(0));
    assert_eq!(c.create(128, 2, |_| Some(0)), Err(Failure::NoStack));
    let mut f = Frame {
        args: [8, 64, 3, 0x101],
        ..Default::default()
    };
    assert_eq!(
        c.create_from(&mut f, |b, e| {
            assert_eq!(e, 0x101);
            Some(b.offset())
        }),
        Ok(1)
    );
    assert_eq!(f.args[0], 1);
    assert_eq!(c.current(), Some(1));
    assert_eq!(c.create(8, 0, |_| None), Err(Failure::Full));
    c.block().unwrap();
    assert_eq!(c.current(), Some(0));
    c.wake(1).unwrap();
    assert_eq!(c.current(), Some(1));
    c.kill(1).unwrap();
    c.kill(0).unwrap();
    assert_eq!(c.kill(0), Err(Failure::NotFound));
    assert_eq!(c.create(128, 1, |b| Some(b.offset())), Ok(0));
}
#[test]
fn overlay_owners() {
    let mut a = [0; 16];
    let mut b = [0; 16];
    let mut first = FastList::<8>::new(&mut a);
    let mut second = FastList::<8>::new(&mut b);
    let token = first.take().unwrap();
    first.bytes(&token).unwrap().fill(255);
    let other = first.take().unwrap();
    assert!(first.take().is_none());
    let token = second.release(token).unwrap_err();
    first.release(token).unwrap();
    first.release(other).unwrap();
    assert!(first.take().is_some());
    assert!(first.take().is_some());
    assert!(first.take().is_none());
}
#[test]
fn x86_call_adapter() {
    assert_eq!(core::mem::size_of::<X86Frame>(), 44);
    let mut frame = X86Frame {
        eax: 3,
        ..Default::default()
    };
    let mut call = X86Call {
        frame: &mut frame,
        args: &[64, 1, 0x20],
    };
    assert_eq!(call.argument(0), Some(3));
    assert_eq!(call.argument(3), Some(0x20));
    call.reply(55);
    assert_eq!(frame.eax, 55);
}
