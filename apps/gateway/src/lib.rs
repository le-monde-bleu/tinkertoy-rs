#![no_std]
#![forbid(unsafe_code)]

struct Output<'a>(&'a mut [u8], usize);
impl Output<'_> {
    fn field(
        &mut self,
        range: core::ops::Range<usize>,
        read: &impl Fn(usize) -> Option<u8>,
    ) -> Option<()> {
        let end = self.1.checked_add(range.len())?;
        for (b, i) in self.0.get_mut(self.1..end)?.iter_mut().zip(range) {
            *b = read(i)?;
        }
        self.1 = end;
        Some(())
    }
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
    handle_from(|i| frame.get(i).copied(), out)
}

/// Independently usable with any stable, bounded byte reader. No dependency on
/// kernel types. Keep ranges for URI options, never a private frame buffer.
pub fn handle_from(read: impl Fn(usize) -> Option<u8>, out: &mut [u8]) -> Option<usize> {
    let first = read(0)?;
    if first & 3 != 1 {
        return None;
    }
    let method = match read(1)? {
        1 => "GET",
        2 => "POST",
        3 => "PUT",
        _ => return None,
    };
    let mut pos = 4 + usize::from(first >> 4);
    let (mut host, mut path, mut port) = (None, None, 80u16);
    let mut key = 0usize;
    loop {
        let h = read(pos)?;
        pos += 1;
        if h == 255 {
            break;
        }
        key += usize::from(h >> 4);
        let end = pos + usize::from(h & 15);
        if end > 32 {
            return None;
        }
        if key != 7 {
            for i in pos..end {
                if !read(i)?.is_ascii_graphic() {
                    return None;
                }
            }
        }
        match key {
            3 => host = Some(pos..end),
            7 if end - pos == 2 => port = u16::from_be_bytes([read(pos)?, read(pos + 1)?]),
            11 => path = Some(pos..end),
            _ => return None,
        }
        pos = end;
    }
    if pos + 4 > 32 {
        return None;
    }
    let mut dst = Output(out, 0);
    dst.append(method.as_bytes())?;
    dst.append(b" ")?;
    dst.field(path?, &read)?;
    dst.append(b" HTTP/1.1\r\nHost: ")?;
    dst.field(host?, &read)?;
    dst.append(b":")?;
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
    dst.field(pos..pos + 4, &read)?;
    Some(dst.1)
}
#[test]
fn rejects_short_output() {
    let frame = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x80\x00\xff\x03";
    assert!(handle(&frame, &mut [0; 8]).is_none());
}

/// One transaction per borrowed or owned request. The port releases the input
/// before returning the length. A rejected frame never sends an old response.
pub fn run(
    mut process: impl FnMut(&mut [u8; 64]) -> Option<usize>,
    mut send: impl FnMut(&[u8]),
) -> ! {
    let mut output = [0; 64];
    loop {
        if let Some(reply) = process(&mut output).and_then(|len| output.get(..len)) {
            send(reply)
        }
    }
}
