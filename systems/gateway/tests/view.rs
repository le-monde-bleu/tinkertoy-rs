#![forbid(unsafe_code)]
use tt_modules::services::pool::Pool;

#[test]
fn view_checks_owner_generation_and_publication() {
    let p = Pool::<(), 2, 2>::new();
    let other = Pool::<(), 2, 2>::new();
    let mut a = p.attach(0).unwrap();
    let mut b = p.attach(1).unwrap();
    let mut c = other.attach(0).unwrap();
    let (t, u, v) = (
        a.request().unwrap(),
        b.request().unwrap(),
        c.request().unwrap(),
    );
    let mut w = p.grant(0, t.sequence()).unwrap();
    assert!(w.push(0xff));
    assert!(a.with_frame(t, |_| panic!()).is_none());
    assert!(w.push(0));
    let done = w.finish().ok().unwrap();
    assert!(a.with_frame(t, |_| panic!()).is_none());
    done.publish();
    for (pool, i) in [(&p, 1), (&other, 0)] {
        let mut w = pool.grant(i, 0).unwrap();
        assert!(w.push(7) && w.push(8) && w.publish().is_ok());
    }
    assert!(b.with_frame(t, |_| panic!()).is_none());
    assert!(c.with_frame(t, |_| panic!()).is_none());
    assert_eq!(b.take(u), Some([7, 8]));
    assert_eq!(c.take(v), Some([7, 8]));
    assert_eq!(
        a.with_frame(t, |view| {
            assert_eq!(view.get(2), None);
            assert_eq!(view.get(usize::MAX), None);
            assert!(p.grant(0, t.sequence()).is_none());
            assert!(p.grant(0, t.sequence() + 4).is_none());
            [view.get(0), view.get(1)]
        }),
        Some([Some(255), Some(0)])
    );
    assert!(a.take(t).is_none());
    let next = a.request().unwrap();
    let mut w = p.grant(0, next.sequence()).unwrap();
    assert!(w.push(9) && w.push(4) && w.publish().is_ok());
    assert!(a.with_frame(t, |_| panic!()).is_none());
    assert_eq!(a.with_frame(next, |view| view.get(0)), Some(Some(9)));
    assert!(a.with_frame(next, |_| panic!()).is_none());
}

#[test]
fn bad_frames_do_not_stall_next_request() {
    let p = Pool::<(), 1, 32>::new();
    let mut r = p.attach(0).unwrap();
    let good = *b"\x05\x02WF\x39localhost\x42\x27\x66\x49/moisture\xff\x80\x00\xff\x03";
    for (i, frame) in [[255; 32], good, good].into_iter().enumerate() {
        let t = r.request().unwrap();
        std::thread::scope(|scope| {
            let mut writer = p.grant(0, t.sequence()).unwrap();
            let h = scope.spawn(move || {
                for b in frame {
                    assert!(writer.push(b));
                }
                assert!(writer.publish().is_ok())
            });
            let mut output = [0; 64];
            let mut fetch = || {
                r.with_frame(t, |v| {
                    demo_gateway::handle_from(
                        |j| v.get(j),
                        &mut output[..if i == 1 { 8 } else { 64 }],
                    )
                })
            };
            let early = fetch();
            h.join().unwrap();
            let len = early.or_else(fetch).unwrap();
            if i == 2 {
                assert_eq!(
                    &output[..len.unwrap()],
                    b"POST /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n\x80\x00\xff\x03"
                );
            } else {
                assert_eq!(len, None)
            }
        });
        assert!(r.take(t).is_none());
    }
}
