//! Streaming printf for 32-bit targets. The caller owns and checks the address space.
#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Format,
    Address,
    Limit,
}

pub trait Arguments {
    fn word(&mut self) -> Option<u32>;
    fn string(&self, address: u32, limit: Option<usize>) -> Option<&[u8]>;
}

fn number(fmt: &mut &[u8]) -> Result<usize, Error> {
    let mut n = 0;
    while let Some(&c @ b'0'..=b'9') = fmt.first() {
        n = n * 10 + (c - b'0') as usize;
        if n > 4096 {
            return Err(Error::Limit);
        }
        *fmt = &fmt[1..];
    }
    Ok(n)
}
fn take(s: &mut &[u8], c: u8) -> bool {
    if s.first() == Some(&c) {
        *s = &s[1..];
        true
    } else {
        false
    }
}
/// Returns the number of bytes formatted. A failing conversion may follow emitted bytes.
pub fn kvprintf(
    fmt: &[u8],
    args: &mut impl Arguments,
    mut output: impl FnMut(u8),
) -> Result<usize, Error> {
    render(fmt, args, |b| {
        if b != 0 {
            output(b)
        }
    })
}
fn render(
    mut fmt: &[u8],
    args: &mut impl Arguments,
    mut output: impl FnMut(u8),
) -> Result<usize, Error> {
    use Error::*;
    let mut count = 0;
    let mut put = |b| {
        if count >= 4096 {
            return Err(Limit);
        }
        count += 1;
        output(b);
        Ok(())
    };
    while let Some((&ch, rest)) = fmt.split_first() {
        fmt = rest;
        if ch == 0 {
            break;
        }
        if ch != b'%' {
            put(ch)?;
            continue;
        }
        let (mut left, mut zero, mut plus, mut space, mut hash) =
            (false, false, false, false, false);
        loop {
            match fmt.first() {
                Some(b'-') => left = true,
                Some(b'0') => zero = true,
                Some(b'+') => plus = true,
                Some(b' ') => space = true,
                Some(b'#') => hash = true,
                _ => break,
            }
            fmt = &fmt[1..];
        }
        let mut width = if take(&mut fmt, b'*') {
            let n = args.word().ok_or(Address)? as i32;
            left |= n < 0;
            n.unsigned_abs() as usize
        } else {
            number(&mut fmt)?
        };
        let precision = if take(&mut fmt, b'.') {
            Some(if take(&mut fmt, b'*') {
                (args.word().ok_or(Address)? as i32).max(0) as usize
            } else {
                number(&mut fmt)?
            })
        } else {
            None
        };
        if width > 4096 || precision.unwrap_or(0) > 4096 {
            return Err(Limit);
        }
        let bits = if take(&mut fmt, b'h') {
            if take(&mut fmt, b'h') {
                8
            } else {
                16
            }
        } else if take(&mut fmt, b'l') {
            if take(&mut fmt, b'l') {
                64
            } else {
                32
            }
        } else if take(&mut fmt, b'j') {
            64
        } else {
            if matches!(fmt.first(), Some(b't' | b'z')) {
                fmt = &fmt[1..]
            }
            32
        };
        let (&c, rest) = fmt.split_first().ok_or(Format)?;
        fmt = rest;
        let mut buf = [0u8; 32];
        let data: &[u8] = match c {
            b'c' => {
                zero = false;
                buf[0] = args.word().ok_or(Address)? as u8;
                &buf[..1]
            }
            b's' => {
                zero = false;
                let address = args.word().ok_or(Address)?;
                let s = args.string(address, precision).ok_or(Address)?;
                &s[..s.len().min(precision.unwrap_or(s.len()))]
            }
            b'i' | b'd' | b'u' | b'x' | b'X' | b'o' | b'b' | b'p' => {
                // Print.h disables long long. Print.c skips the conversion without advancing va_list.
                if bits == 64 && c != b'p' {
                    continue;
                }
                let raw = args.word().ok_or(Address)?;
                let signed = matches!(c, b'd' | b'i');
                // ARM GCC defaults to unsigned plain char, including the cast in %hhd.
                let n = match bits {
                    8 => raw as u8 as u32,
                    16 if signed => raw as i16 as i32 as u32,
                    16 => raw as u16 as u32,
                    _ => raw,
                };
                let mut value = if signed { (n as i32).unsigned_abs() } else { n };
                let sign = if !signed {
                    None
                } else if (n as i32) < 0 {
                    Some(b'-')
                } else if plus {
                    Some(b'+')
                } else if space {
                    Some(b' ')
                } else {
                    None
                };
                let base = match c {
                    b'x' | b'X' | b'p' => 16,
                    b'b' => 2,
                    b'o' => 8,
                    _ => 10,
                };
                if c == b'p' {
                    width = 8;
                    zero = true
                } else if precision.is_some() {
                    zero = false
                }
                let mut len = 0;
                if value != 0 || precision.is_none() {
                    loop {
                        let d = (value % base) as u8;
                        buf[len] = if d < 10 {
                            b'0' + d
                        } else {
                            (if matches!(c, b'X' | b'p') { b'A' } else { b'a' }) + (d - 10)
                        };
                        len += 1;
                        value /= base;
                        if value == 0 {
                            break;
                        }
                    }
                }
                // The original 32-byte reverse buffer applies precision only for right alignment.
                if !left {
                    let w = if zero {
                        width.saturating_sub(sign.is_some() as usize)
                    } else {
                        0
                    };
                    let end = w.max(precision.unwrap_or(0)).min(buf.len()).max(len);
                    buf[len..end].fill(b'0');
                    len = end;
                }
                if hash && n != 0 && base != 10 {
                    if precision.is_none() && len == width {
                        len = len.saturating_sub(if base == 16 { 2 } else { 1 });
                    }
                    if len < buf.len() && base != 8 {
                        buf[len] = if c == b'p' { b'X' } else { c };
                        len += 1;
                    }
                    if len < buf.len() {
                        buf[len] = b'0';
                        len += 1
                    }
                }
                if let Some(ch) = sign {
                    if len < buf.len() {
                        buf[len] = ch;
                        len += 1
                    }
                }
                buf[..len].reverse();
                &buf[..len]
            }
            _ => {
                put(c)?;
                continue;
            }
        };
        let pad = width.saturating_sub(data.len());
        if !left && !zero {
            for _ in 0..pad {
                put(b' ')?
            }
        }
        for &b in data {
            put(b)?
        }
        if left {
            for _ in 0..pad {
                put(b' ')?
            }
        }
    }
    Ok(count)
}

/// Return the full formatted length, even if the destination was truncated.
pub fn vsnprintf(dst: &mut [u8], fmt: &[u8], args: &mut impl Arguments) -> Result<usize, Error> {
    let mut pos = 0;
    let result = render(fmt, args, |byte| {
        if pos + 1 < dst.len() {
            dst[pos] = byte;
            pos += 1;
        }
    });
    if !dst.is_empty() {
        dst[pos] = 0;
    }
    result
}
pub use kvprintf as fctprintf;
pub use vsnprintf as snprintf;
pub fn sprintf(dst: &mut [u8], fmt: &[u8], args: &mut impl Arguments) -> Result<usize, Error> {
    let count = vsnprintf(dst, fmt, args)?;
    if count >= dst.len() {
        Err(Error::Limit)
    } else {
        Ok(count)
    }
}
pub fn dump(bytes: &[u8], width: usize, mut emit: impl FnMut(u8)) {
    const HEX: &[u8] = b"0123456789ABCDEF";
    for row in bytes.chunks(width.max(1)) {
        for (i, &b) in row.iter().enumerate() {
            if i != 0 {
                emit(b' ')
            }
            emit(HEX[(b >> 4) as usize]);
            emit(HEX[(b & 15) as usize]);
        }
        emit(b'\n');
    }
}
