use super::*;
use tt_composition::{Binding, Table};
use tt_modules::{
    scheduler::assembly::{create_ranked, Handle, Kill},
    services::{Call, Decision},
};
pub(super) struct Props {
    pub(super) extra: (u8, u16),
    pub(super) base: Packed,
}
impl Status for Props {
    fn state(&self) -> State {
        self.base.state()
    }
    fn set_state(&mut self, s: State) {
        self.base.set_state(s)
    }
}
impl Priority for Props {
    fn priority(&self) -> u8 {
        self.base.priority()
    }
}
impl MutableLevel for Props {
    fn set_level(&mut self, p: u8) -> bool {
        self.base.set_level(p)
    }
}
impl Recipe<Routine<Self>> for Node {
    const TABLE: Table<Routine<Self>> =
        Table::new(&[Binding::route(32, open), Binding::route(33, close)]);
}
fn open(n: &mut Node, r: Request) -> Decision {
    let Some(a) = Admit::parse(r.value) else {
        return r.deny();
    };
    let mut selected = None;
    let res = n.tasks.create(
        |i| Chain(SetLevel(a.level), SetState(State::Ready)).init(build(i, a)?),
        |i, t| {
            let Ok(next) = create_ranked(&mut n.run, i, t) else {
                return false;
            };
            selected = next;
            true
        },
    );
    let Ok(id) = res else { return r.deny() };
    assert!(selected == Some(0));
    if id == 0 {
        n.tasks.transition(id, State::Running).unwrap();
    }
    r.resume(r.caller, id as u8 as u32)
}
fn close(n: &mut Node, r: Request) -> Decision {
    let Ok(id) = u8::try_from(r.value) else {
        return r.deny();
    };
    let mut ticket = 0;
    let mut next = None;
    let result = n.tasks.retire(
        id.into(),
        |id, _| {
            let Ok(choice) = n.run.send(Kill(id)) else {
                return false;
            };
            next = choice;
            true
        },
        |t: Job| {
            t.retire(
                drop,
                |p: Props| {
                    n.released = p.extra.0;
                    ticket = p.extra.1;
                },
                drop,
            )
        },
    );
    if result.is_err() {
        return r.deny();
    }
    assert!(next == Some(0) && n.released != 0);
    r.resume(r.caller, ticket.into())
}
pub(super) fn admit(p: &mut impl Call<32>, a: Admit) -> Option<u8> {
    p.call(a.pack()).try_into().ok()
}
pub(super) fn cancel(p: &mut impl Call<33>, a: Cancel) -> Option<u16> {
    p.call(a.0.into()).try_into().ok()
}
