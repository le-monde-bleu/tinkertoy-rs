//! Boards bind IRQ lines. CPUs supply the software trap number.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Cause {
    Service,
    Tick,
    Receive,
    Fault,
}
pub const fn decode<const SVC: u32, const TIMER: u32, const UART: u32>(vector: u32) -> Cause {
    const {
        assert!(SVC != TIMER && SVC != UART && TIMER != UART);
    }
    match vector {
        n if n == SVC => Cause::Service,
        n if n == TIMER => Cause::Tick,
        n if n == UART => Cause::Receive,
        _ => Cause::Fault,
    }
}
