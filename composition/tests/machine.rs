#![cfg(feature = "machine")]
#![forbid(unsafe_code)]
use tt_composition::machine::{activation, Routed, Routes};
use tt_startup::{Action, Context, Policy, Trap};

struct Key;
impl TryFrom<u8> for Key {
    type Error = ();
    fn try_from(id: u8) -> Result<Self, ()> {
        assert!(id >= 16);
        (id == 31).then_some(Key).ok_or(())
    }
}
struct Counter(u32);
impl Routes for Counter {
    type Key = Key;
    fn service(&mut self, ctx: Context, _: Key, value: u32) -> Action {
        self.0 += 1;
        Action::Run(ctx.current, value)
    }
    fn receive(&mut self, ctx: Context) -> Action {
        Action::Run(ctx.current, 42)
    }
}

fn ctx() -> Context {
    Context {
        current: 7,
        window_start: 0,
        offset: 0,
        read: || None,
    }
}

#[test]
fn traps_are_disjoint_and_reserved_ids_never_reach_the_decoder() {
    let mut state = Routed(Counter(0));
    for id in 0..=255 {
        let Action::Run(7, result) = state.handle(ctx(), Trap::Service(id), 0) else {
            panic!()
        };
        assert_eq!(result, if id == 31 { 0 } else { u32::MAX });
    }
    assert!(matches!(
        state.handle(ctx(), Trap::Tick, 0),
        Action::Run(7, u32::MAX)
    ));
    assert!(matches!(
        state.handle(ctx(), Trap::Receive, 0),
        Action::Run(7, 42)
    ));
    assert_eq!(state.0 .0, 1);
}

#[test]
fn queued_immediate_and_failed_activation() {
    extern "C" fn handler() -> ! {
        panic!()
    }
    assert!(matches!(activation(7, Ok(None)), Action::Run(7, 0)));
    assert!(matches!(activation(7, Ok(Some(handler))), Action::Enter(_)));
    assert!(matches!(
        activation(7, Err(tt_modules::execution::Error::Full)),
        Action::Run(7, u32::MAX)
    ));
}
