#![no_std]
#![forbid(unsafe_code)]

mod client;
use tt_composition::{Binding, Client, Recipe, Table};
use tt_modules::services::Service;

pub struct Calibration;
impl Service for Calibration {
    fn handle(value: u32) -> u32 {
        value.saturating_add(7)
    }
}

pub struct Field;
impl Recipe for Field {
    const TABLE: Table = Table::new(&[Binding::new::<Calibration>(32)]);
}

pub fn read(send: impl FnMut(u8, u32) -> u32) -> u32 {
    client::sample(&mut Client::<Field, _>::new(send))
}

pub fn local() -> u32 {
    read(|id, value| Field::TABLE.dispatch(id, value).unwrap())
}
