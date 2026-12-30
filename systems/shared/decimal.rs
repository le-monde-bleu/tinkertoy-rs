//! Report a measured result without linking a formatting backend.
pub fn write(mut value: u32) {
    let mut buf = [0u8; 10];
    let mut i = buf.len();
    loop {
        i -= 1;
        buf[i] = b'0' + (value % 10) as u8;
        value /= 10;
        if value == 0 {
            tt_startup::write(&buf[i..]);
            return;
        }
    }
}
