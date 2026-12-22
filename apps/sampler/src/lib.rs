#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::app::{Pool, Sampler};
#[derive(Default)]
pub struct App;
impl Sampler for App {
    fn sample(&mut self, storage: &mut impl Pool, _client: u8, _id: u16, value: u8) -> u8 {
        let key = storage.put(value).expect("free staging slot");
        storage.take(key).expect("staged sample")
    }
}
