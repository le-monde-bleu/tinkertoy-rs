#![no_std]
#![forbid(unsafe_code)]

struct Output<'a>(&'a mut [u8], usize);
impl Output<'_> {
    fn append(&mut self, bytes: &[u8]) -> Option<()> {
        let end = self.1.checked_add(bytes.len())?;
        self.0.get_mut(self.1..end)?.copy_from_slice(bytes);
        self.1 = end;
        Some(())
    }
}
/// EmulationController places version in the low bits of a C++ bitfield.
/// Supports its short URI options and a four-byte opaque payload.
pub fn handle(frame: &[u8; 32], out: &mut [u8]) -> Option<usize> {
    if frame[0] & 3 != 1 {
        return None;
    }
    let method = match frame[1] {
        1 => "GET",
        2 => "POST",
        3 => "PUT",
        _ => return None,
    };
    let mut pos = 4 + usize::from(frame[0] >> 4);
    let (mut host, mut path, mut port) = (None, None, 80u16);
    let mut key = 0usize;
    loop {
        let h = *frame.get(pos)?;
        pos += 1;
        if h == 255 {
            break;
        }
        key += usize::from(h >> 4);
        let len = usize::from(h & 15);
        let bytes = frame.get(pos..pos + len)?;
        pos += len;
        if !matches!(key, 7) && bytes.iter().any(|b| !b.is_ascii_graphic()) {
            return None;
        }
        match key {
            3 => host = Some(bytes),
            7 => port = u16::from_be_bytes(bytes.try_into().ok()?),
            11 => path = Some(bytes),
            _ => return None,
        }
    }
    let payload = frame.get(pos..pos + 4)?;
    let mut dst = Output(out, 0);
    {
        // Host and path are already restricted to printable ASCII.
        for part in [
            method.as_bytes(),
            b" ",
            path?,
            b" HTTP/1.1\r\nHost: ",
            host?,
            b":",
        ] {
            dst.append(part)?;
        }
        let mut decimal = [0u8; 5];
        let mut start = decimal.len();
        loop {
            start -= 1;
            decimal[start] = b'0' + (port % 10) as u8;
            port /= 10;
            if port == 0 {
                break;
            }
        }
        dst.append(&decimal[start..])?;
        dst.append(b"\r\n\r\n")?;
    }
    dst.append(payload)?;
    Some(dst.1)
}

#[test]
fn rejects_short_output() {
    let frame = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x80\x00\xff\x03";
    assert!(handle(&frame, &mut [0; 8]).is_none());
}
