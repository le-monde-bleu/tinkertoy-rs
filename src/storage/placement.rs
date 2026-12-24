//! Stateless placement over a read-only projection of the live extents.
use crate::grant::{Candidate, Placement, View, UNIT};
pub struct FirstFit;
pub struct BuddyFit;
pub struct BitmapFit;
pub struct Fixed<const SIZE: usize>;
fn gap(v: View<'_>, length: usize, step: usize) -> Option<Candidate> {
    let mut start = 0;
    for b in v.occupied() {
        if start + length <= b.start {
            break;
        }
        start = (b.start + b.length).checked_next_multiple_of(step)?;
    }
    (start + length <= v.capacity()).then_some(Candidate { start, length })
}
impl Placement for FirstFit {
    fn suggest(v: View<'_>, n: usize) -> Option<Candidate> {
        gap(v, n, UNIT)
    }
}
impl Placement for BuddyFit {
    fn suggest(v: View<'_>, n: usize) -> Option<Candidate> {
        if !v.capacity().is_power_of_two() {
            return None;
        }
        let size = n.checked_next_power_of_two()?;
        gap(v, size, size)
    }
}
impl<const SIZE: usize> Placement for Fixed<SIZE> {
    fn suggest(v: View<'_>, n: usize) -> Option<Candidate> {
        if SIZE < n || SIZE > v.capacity() || SIZE % UNIT != 0 {
            return None;
        }
        gap(v, SIZE, SIZE)
    }
}
impl Placement for BitmapFit {
    fn suggest(v: View<'_>, n: usize) -> Option<Candidate> {
        if v.capacity() > 128 * UNIT {
            return None;
        }
        let mut bits = [0u32; 4];
        for b in v.occupied() {
            for i in b.start / UNIT..(b.start + b.length) / UNIT {
                bits[i / 32] |= 1 << (i % 32)
            }
        }
        let mut run = 0;
        for i in 0..v.capacity() / UNIT {
            if bits[i / 32] & (1 << (i % 32)) != 0 {
                run = 0;
                continue;
            }
            run += UNIT;
            if run == n {
                return Some(Candidate {
                    start: (i + 1) * UNIT - n,
                    length: n,
                });
            }
        }
        None
    }
}
