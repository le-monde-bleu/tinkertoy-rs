#![forbid(unsafe_code)]
use tinkertoy_rs::scheduler::{Linked, Ready, RoundRobin, Rules};
use tt_resource_guards::CheckedReady;

// Compare a fresh provider with the independent ledger through two reuses.
// Explore every priority pair, insertion order, first removal and replacement level.
#[test]
fn linked_fifo() {
    let mut cases = 0;
    for first in 0..2 {
        for a in 0..4 {
            for b in 0..4 {
                for remove in 0..2 {
                    for c in 0..4 {
                        let mut q = CheckedReady::<_, 2, 4>::new(Linked::<2, 4>::default());
                        let mut levels = [a, b];
                        let mut model = vec![];
                        for id in [first, first ^ 1, remove] {
                            if model.len() == 2 {
                                q.remove(levels[remove], remove);
                                model.retain(|&(_, i)| i != remove);
                                assert_eq!(q.top(), model.first().copied());
                                levels[remove] = c;
                            }
                            let l = levels[id];
                            model.push((l, id));
                            model.sort_by_key(|&(priority, _)| 3 - priority);
                            q.push(l, id, RoundRobin::before);
                            assert_eq!(q.top(), model.first().copied());
                        }
                        for (l, id) in model {
                            assert_eq!(q.top(), Some((l, id)));
                            q.remove(l, id);
                        }
                        assert_eq!(q.top(), None);
                        assert!(!q.degraded());
                        cases += 1;
                    }
                }
            }
        }
    }
    assert_eq!(cases, 256);
}
