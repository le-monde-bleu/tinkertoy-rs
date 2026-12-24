// Appended only to the private test copy of lib.rs.
#[cfg(test)]
mod audit45 {
    use super::*;

    fn prefer<const I: usize>(r: Ready<'_>) -> TaskId<'_> {
        assert!(r.get(usize::MAX).is_none());
        r.get(I).or_else(|| r.get(1 - I)).unwrap()
    }

    #[test]
    fn all_two_slot_switches() {
        for running in 0..2 {
            let other = 1 - running;
            for peer in [false, true] {
                for exit in [false, true] {
                    for first in 0..2 {
                        let mut c = Contexts {
                            saved: [None; 2],
                            running,
                        };
                        if peer {
                            c.saved[other] = Some(100 + other);
                        }
                        let choose: Selector = if first == 0 { prefer::<0> } else { prefer::<1> };
                        let live = |id| if id == running { !exit } else { peer };
                        let expected = [first, 1 - first].into_iter().find(|&id| live(id));
                        let result = c.switch(100 + running, exit, choose);
                        assert_eq!(result, expected.map(|id| 100 + id));
                        if let Some(id) = expected {
                            assert_eq!(c.running, id);
                        }
                        for i in 0..2 {
                            assert_eq!(
                                c.saved[i],
                                (live(i) && Some(i) != expected).then_some(100 + i)
                            );
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn selector_panic_never_restores() {
        extern crate std;
        let mut c = Contexts {
            saved: [None, Some(2)],
            running: 0,
        };
        let err = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            c.switch(1, false, |_| panic!("stop"))
        }));
        assert!(err.is_err());
        assert_eq!(c.saved, [Some(1), Some(2)]);
        // Production panic never returns. Never re-enter c after this point.
    }
}
