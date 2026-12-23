#![no_std]
#![forbid(unsafe_code)]
use tt_interfaces::{Pool, Sampler};
#[derive(Default)]
pub struct App;
impl Sampler for App {
    fn checked(
        &mut self,
        store: &mut impl Pool,
        _client: u8,
        _id: u16,
        value: u8,
    ) -> Result<u8, tt_interfaces::StageError> {
        use tt_interfaces::StageError::*;
        let key = store.put(value).ok_or(Refused)?;
        if store.take(key) == Some(value) {
            Ok(value)
        } else {
            Err(Corrupt)
        }
    }
    fn sample(&mut self, storage: &mut impl Pool, _client: u8, _id: u16, value: u8) -> u8 {
        let key = storage.put(value).expect("free staging slot");
        storage.take(key).expect("staged sample")
    }
}
