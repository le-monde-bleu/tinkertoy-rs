#![forbid(unsafe_code)]
use tt_composition::{
    dispatch::{dispatch_with, Routine},
    typed::{serve, Invoke, Operation},
    typed_routes, Client, Recipe,
};
use tt_modules::services::Request;

struct Read(u8);
impl Operation for Read {
    const ID: u8 = 32;
    type Reply = u8;
    fn encode(self) -> u32 {
        self.0.into()
    }
    fn decode(word: u32) -> Option<Self> {
        Some(Self(word.try_into().ok()?))
    }
}
struct Direct;
struct Adjusted;
fn word(_: &mut usize, r: Request) -> tt_modules::services::Decision {
    r.resume(r.caller, r.value)
}
typed_routes!(Direct, usize {Read=>read}, raw {34=>word});

#[test]
fn legacy_words_keep_all_bits_alongside_typed_operations() {
    use tt_modules::services::Call;
    let mut calls = 0;
    let mut port = Client::<Direct, _, Routine<usize>>::new(|id, value| {
        dispatch_with(
            &Direct::TABLE,
            &mut calls,
            Request {
                caller: 0,
                id,
                value,
            },
            &mut (),
        )
        .result
    });
    assert_eq!(Call::<34>::call(&mut port, u32::MAX), u32::MAX);
    assert_eq!(Call::<34>::call(&mut port, 0xff00_eeff), 0xff00_eeff);
    assert_eq!(app(&mut port), Some(8));
    assert_eq!(calls, 1);
}
typed_routes!(Adjusted, usize {Read=>adjust});
fn read(state: &mut usize, caller: usize, Read(x): Read) -> Option<(usize, u8)> {
    if x == 0 {
        return None;
    }
    *state += 1;
    Some((caller, x))
}
fn adjust(state: &mut usize, caller: usize, Read(x): Read) -> Option<(usize, u8)> {
    read(state, caller, Read(x.checked_add(1)?))
}
fn app(port: &mut impl Invoke<Read>) -> Option<u8> {
    port.request(Read(8))
}

#[test]
fn one_application_two_providers() {
    let mut calls = 0;
    let mut wire = |table: &tt_composition::Table<Routine<usize>>, id, value| {
        let r = Request {
            caller: 3,
            id,
            value,
        };
        let d = dispatch_with(table, &mut calls, r, &mut ());
        assert_eq!(d.next, 3);
        d.result
    };
    assert_eq!(
        app(&mut Client::<Direct, _, Routine<usize>>::new(|id, v| wire(
            &Direct::TABLE,
            id,
            v
        ))),
        Some(8)
    );
    assert_eq!(
        app(&mut Client::<Adjusted, _, Routine<usize>>::new(|id, v| {
            wire(&Adjusted::TABLE, id, v)
        })),
        Some(9)
    );
    assert_eq!(calls, 2);
}

#[test]
fn malformed_calls_and_replies_fail_closed() {
    let mut calls = 0;
    for (id, value) in [(32, 0), (32, 256), (32, u32::MAX), (33, 1), (1, 1)] {
        let r = Request {
            caller: 4,
            id,
            value,
        };
        assert_eq!(
            dispatch_with(&Direct::TABLE, &mut calls, r, &mut ()),
            r.deny()
        );
        if id == Read::ID {
            assert_eq!(serve(&mut calls, r.caller, r.value, read), r.deny());
        }
    }
    assert_eq!(calls, 0);
    for reply in [256, 65535, 65536, u32::MAX] {
        assert_eq!(
            app(&mut Client::<Direct, _, Routine<usize>>::new(|_, _| reply)),
            None
        );
    }
}

#[test]
fn same_client_without_dispatch_table() {
    use tt_modules::syscall::{Call, Catalog, Provides};
    struct Local;
    impl Catalog<Local> for Local {
        const IDS: [bool; 256] = {
            let mut ids = [false; 256];
            ids[Read::ID as usize] = true;
            ids
        };
    }
    impl Provides<Local, Read> for Local {}
    let mut port = Client::<Local, _, Local>::new(|id, word| match id {
        Read::ID => word,
        _ => panic!(),
    });
    assert_eq!(app(&mut port), Some(8));
    assert_eq!(Call::<32>::call(&mut port, 9), 9);
}
