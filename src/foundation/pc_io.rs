pub fn out(port: u16, value: u8) {
    // SAFETY: CPL0, ports selected only by the trusted PC adapter.
    unsafe { core::arch::asm!("out dx,al",in("dx")port,in("al")value) }
}
pub fn write(bytes: &[u8]) {
    for &b in bytes {
        out(0x3f8, b)
    }
}
#[allow(dead_code)]
pub fn input(port: u16) -> u8 {
    let b: u8;
    // SAFETY: CPL0, ports selected only by the trusted PC adapter.
    unsafe { core::arch::asm!("in al,dx",in("dx")port,out("al")b) }
    b
}
