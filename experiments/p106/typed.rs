use super::*;
use tt_composition::{
    typed::{Invoke, Operation},
    typed_routes,
};
use tt_modules::services::task;
pub(super) type Props = With<Packed, (u8, u16)>;
impl Operation for Admit {
    const ID: u8 = 32;
    type Reply = u8;
    fn encode(self) -> u32 {
        self.pack()
    }
    fn decode(v: u32) -> Option<Self> {
        Self::parse(v)
    }
}
impl Operation for Cancel {
    const ID: u8 = 33;
    type Reply = u16;
    fn encode(self) -> u32 {
        self.0.into()
    }
    fn decode(v: u32) -> Option<Self> {
        Some(Self(v.try_into().ok()?))
    }
}
typed_routes!(Node, Node {Admit=>open,Cancel=>close});
fn open(n: &mut Node, caller: usize, a: Admit) -> Option<(usize, u8)> {
    let (id, selected) = task::create(
        &mut n.tasks,
        &mut n.run,
        |i| build(i, a),
        Chain(SetLevel(a.level), SetState(State::Ready)),
    )
    .ok()?;
    assert!(selected == Some(0));
    if id == 0 {
        n.tasks.transition(id, State::Running).unwrap();
    }
    Some((caller, id as u8))
}
fn close(n: &mut Node, caller: usize, Cancel(id): Cancel) -> Option<(usize, u16)> {
    let mut ticket = 0;
    let next = task::remove(&mut n.tasks, &mut n.run, id.into(), |t: Job| {
        t.retire(
            drop,
            (
                |(sensor, value)| {
                    n.released = sensor;
                    ticket = value;
                },
                drop,
            ),
            drop,
        )
    })
    .ok()?;
    assert!(next == Some(0) && n.released != 0);
    Some((caller, ticket))
}
pub(super) fn admit(p: &mut impl Invoke<Admit>, a: Admit) -> Option<u8> {
    p.request(a)
}
pub(super) fn cancel(p: &mut impl Invoke<Cancel>, a: Cancel) -> Option<u16> {
    p.request(a)
}
