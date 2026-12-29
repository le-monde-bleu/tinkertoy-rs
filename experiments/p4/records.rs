#![no_std]
#![forbid(unsafe_code)]
use core::mem::{align_of, size_of};
use tt_modules::task::{State::*, *};

// Independent record, intentionally no Task or Attributes field.
struct Local {
    key: usize,
    rank: u8,
    phase: State,
}
impl Identifier for Local {
    fn id(&self) -> usize {
        self.key
    }
}
impl Status for Local {
    fn state(&self) -> State {
        self.phase
    }
    fn set_state(&mut self, s: State) {
        self.phase = s
    }
}
impl Priority for Local {
    fn priority(&self) -> u8 {
        self.rank
    }
}
impl MutableLevel for Local {
    fn set_level(&mut self, p: u8) -> bool {
        self.rank = p;
        true
    }
}
impl Retirable for Local {}

fn exercise<T: Retirable + Identifier + MutableLevel>(build: impl Fn(usize) -> T) {
    let mut c = Controller::<T, 2>::default();
    let mut finished = 0;
    for count in [2, 1] {
        for i in 0..count {
            let slot = c
                .create(
                    |k| Ok::<_, ()>(build(k)),
                    |k, t| t.id() == k && t.priority() == 1,
                )
                .unwrap();
            assert_eq!(slot, i);
            c.transition(i, Running).unwrap();
            c.transition(i, Blocked).unwrap();
            c.set_priority(i, 2).unwrap();
            c.transition(i, Ready).unwrap();
            assert_eq!(c.get(i).unwrap().priority(), 2);
        }
        for key in (0..count).rev() {
            c.retire(key, |k, t| t.id() == k, |_: T| finished += 1)
                .unwrap();
            assert!(c.get(key).is_none());
            assert_eq!(
                c.retire(key, |_, _| panic!(), |_| panic!()),
                Err(Error::Missing)
            );
        }
    }
    assert_eq!(finished, 3);
}

pub fn verify() {
    let stack = |slot| Recyclable {
        slot,
        allocation: 0u16,
    };
    exercise(|id| {
        Task::new(
            stack(id),
            Attributes {
                id,
                priority: 1,
                state: Ready,
                quantum: (),
            },
            (),
        )
    });
    exercise(|id| Task::new(stack(id), Packed::new(id, 1, Ready).unwrap(), ()));
    exercise(|key| Local {
        key,
        rank: 1,
        phase: Ready,
    });
}

#[test]
fn replacements() {
    verify()
}

const fn layout<T>() -> [u32; 5] {
    [
        size_of::<T>() as u32,
        align_of::<T>() as u32,
        size_of::<[T; 4]>() as u32,
        size_of::<Option<T>>() as u32,
        size_of::<Controller<T, 4>>() as u32,
    ]
}
#[used]
pub static P4_LAYOUT: [[u32; 5]; 6] = [
    layout::<Task<Dedicated>>(),
    layout::<Task<Dedicated, Level>>(),
    layout::<Task<Dedicated, Level, Reply>>(),
    layout::<Task<Recyclable<u16>, Attributes>>(),
    layout::<Task<Recyclable<u16>, Packed>>(),
    layout::<Local>(),
];
