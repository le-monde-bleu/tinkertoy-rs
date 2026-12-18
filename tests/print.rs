use tinkertoy_rs::print::{kvprintf, Arguments, Error};
struct Words<'a>(&'a [u32]);
impl Arguments for Words<'_> {
    fn word(&mut self) -> Option<u32> {
        let (v, next) = self.0.split_first()?;
        self.0 = next;
        Some(*v)
    }
    fn string(&self, addr: u32, _: Option<usize>) -> Option<&[u8]> {
        if addr == 1 {
            Some(b"hello")
        } else {
            None
        }
    }
}
fn render(fmt: &[u8], words: &[u32]) -> Result<String, Error> {
    let mut bytes = vec![];
    let n = kvprintf(fmt, &mut Words(words), |b| bytes.push(b))?;
    assert_eq!(bytes.len(), n);
    Ok(String::from_utf8(bytes).unwrap())
}
#[test]
fn arm_print_profile() {
    assert_eq!(
        render(b"%d %hd %hhd %u %p", &[1 << 31, 65535, 255, u32::MAX, 0xab]).unwrap(),
        "-2147483648 -1 255 4294967295 000000AB"
    );
    assert_eq!(
        render(b"%#08x %-6.2s %*.*u", &[42, 1, 6, 3, 2]).unwrap(),
        "0x00002a he        002"
    );
    assert_eq!(render(b"%f%g%lld%u", &[7]).unwrap(), "fg7");
    assert_eq!(
        render(b"%#b %#o %+d % .0d", &[5, 9, 7, 0]).unwrap(),
        "0b101 011 +7  "
    );
}
#[test]
fn limits_and_bad_inputs() {
    assert_eq!(render(b"%", &[]), Err(Error::Format));
    assert_eq!(render(b"%d", &[]), Err(Error::Address));
    assert_eq!(render(b"%s", &[2]), Err(Error::Address));
    assert_eq!(render(b"%*u", &[1 << 31, 1]), Err(Error::Limit));
    assert_eq!(render(b"%4096u!", &[1]), Err(Error::Limit));
    assert_eq!(render(b"%42949672960x", &[1]), Err(Error::Limit));
}

#[test]
fn bounded_writes_and_dump() {
    use tinkertoy_rs::print::*;
    let mut buf = [0xff; 4];
    assert_eq!(sprintf(&mut buf, b"%u", &mut Words(&[123])), Ok(3));
    assert_eq!(&buf, b"123\0");
    assert_eq!(
        sprintf(&mut buf, b"1234", &mut Words(&[])),
        Err(Error::Limit)
    );
    let mut out = vec![];
    dump(&[0, 15, 255], 2, |c| out.push(c));
    assert_eq!(out, b"00 0F\nFF\n");
}
