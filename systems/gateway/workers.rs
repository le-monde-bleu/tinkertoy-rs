//! Dedicated task construction and blocking receive service.
use super::*;
pub(crate) struct Gateway(pub(crate) Workers);
impl Mapper<Frame> for Gateway {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let w = &mut self.0;
        let id = w.current();
        let sp = f as *mut Frame as usize;
        require(sp >= base(id) && sp + 64 <= base(id) + STACK);
        w.threads[id].stack.save(sp);
        match r {
            Request::Service(3) => {
                let addr = f.args[1] as usize;
                let n = f.args[2] as usize;
                if addr >= sp + 64
                    && addr
                        .checked_add(n)
                        .is_some_and(|end| end <= base(id) + STACK)
                    && w.block(addr, n).is_some()
                {
                    // The result is committed only when the last byte arrives.
                    f.reply(0);
                } else {
                    f.reply(u32::MAX)
                }
            }
            Request::Receive => {}
            _ => output(r, f),
        }
        // Drain only while a receiver owns a buffer. Mask RX until a thread blocks.
        while let Some(receiver) = w.receiver() {
            if !DataPort.ready() {
                break;
            }
            let (owner, saved, addr, len) = receiver.destination();
            require(
                saved >= base(owner)
                    && saved <= base(owner) + STACK - 64
                    && addr >= saved + 64
                    && addr
                        .checked_add(len)
                        .is_some_and(|end| end <= base(owner) + STACK),
            );
            // SAFETY: this blocked receiver lent its buffer to SVC. The range
            // excludes the saved frame and expires before the task resumes.
            let bytes =
                unsafe { core::slice::from_raw_parts_mut(addr as *mut MaybeUninit<u8>, len) };
            if let Some(done) = receiver
                .drain_into(bytes, || DataPort.read())
                .unwrap_or_else(|_| fatal())
            {
                let t = &w.threads[done];
                let n = t.io.done as u32;
                if done == id {
                    f.reply(n)
                } else {
                    // This is a distinct blocked thread's saved exception frame.
                    unsafe { (*(t.stack.sp() as *mut Frame)).reply(n) }
                }
            }
        }
        DataPort.rx_irq(w.pending());
        w.threads[w.current()].stack.sp()
    }
}

pub(crate) fn make_gateway() -> Gateway {
    let tops = stack_tops();
    let threads = core::array::from_fn(|id| {
        let top = tops[id];
        let build = Chain(
            |mut t: Thread| {
                t.stack.save(top);
                Ok::<_, ()>(t)
            },
            |mut t: Thread| {
                t.stack.save(frame(
                    t.stack.sp(),
                    if id == 0 {
                        idle as usize
                    } else {
                        translator as usize
                    },
                ));
                Ok(t)
            },
        );
        build
            .init(Task {
                stack: Dedicated::default(),
                properties: (),
                io: Receive::default(),
            })
            .unwrap()
    });
    Gateway(Workers::new(threads))
}
