#![forbid(unsafe_code)]
use tt_modules::services::pool::Pool;
#[test]
fn differential() {
    let p = Pool::<(), 1, 32>::new();
    let mut rx = p.attach(0).unwrap();
    let seeds = [
        *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x80\x00\xff\x03",
        *b"\x01\x01\x00\x00\x31x\x81y\xffabcd...................",
    ];
    let mut n = 0;
    for seed in seeds {
        for i in 0..32 {
            for val in 0..=255 {
                let mut input = seed;
                input[i] = val;
                let t = rx.request().unwrap();
                let mut w = p.grant(0, t.sequence()).unwrap();
                for b in input {
                    assert!(w.push(b));
                }
                assert!(w.publish().is_ok());
                let mut a = [0u8; 64];
                let mut b = [0u8; 64];
                let expected = original::handle(&input, &mut a);
                let got = rx
                    .with_frame(t, |v| current::handle_from(|j| v.get(j), &mut b))
                    .unwrap();
                assert_eq!(expected, got);
                if let Some(len) = expected {
                    assert_eq!(a[..len], b[..len]);
                }
                n += 1;
            }
        }
    }
    assert_eq!(n, 16384);
    println!("P22 differential {n} inputs");
}
