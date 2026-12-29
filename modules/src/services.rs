//! Bounded, synchronous request processing, derived from N30's Gateway port.

/// Write at most OUT bytes and return the number produced. None rejects the input.
pub trait Process<const IN: usize, const OUT: usize> {
    fn handle(input: &[u8; IN], output: &mut [u8; OUT]) -> Option<usize>;
}

/// Only expose the reported prefix, and reject an invalid length.
pub fn invoke<'a, const IN: usize, const OUT: usize, A: Process<IN, OUT>>(
    input: &[u8; IN],
    output: &'a mut [u8; OUT],
) -> Option<&'a [u8]> {
    let len = A::handle(input, output)?;
    output.get(..len)
}
