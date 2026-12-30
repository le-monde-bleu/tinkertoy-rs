#![no_std]
#![forbid(unsafe_code)]
pub const SAMPLES: [u8; 2] = [17, 25];
pub fn stage(sample: &mut u8) -> u8 {
    *sample
}

pub fn source(mut send: impl FnMut(u8)) {
    for value in SAMPLES {
        send(value)
    }
}
pub fn run<T>(
    pipe: &mut T,
    mut acquire: impl FnMut(&mut T),
    mut take: impl FnMut(&mut T) -> Option<u8>,
) -> u32 {
    for _ in SAMPLES {
        acquire(pipe)
    }
    let mut sum = 0;
    for _expected in SAMPLES {
        let v = take(pipe).unwrap();
        #[cfg(feature = "acceptance")]
        assert!(v == _expected);
        sum += u32::from(v);
    }
    #[cfg(feature = "acceptance")]
    assert!(take(pipe).is_none() && sum == 42);
    sum
}
