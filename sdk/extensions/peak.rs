#![no_std]
#![forbid(unsafe_code)]
use tinkertoy_rs::app::{Pool, Sampler};

/// Keep one maximum per logical client across successive waits.
#[derive(Default)]
pub struct App([Option<usize>; 2]);
impl Sampler for App {
    fn sample(&mut self, pool: &mut impl Pool, client: u8, _: u16, value: u8) -> u8 {
        let key = &mut self.0[usize::from(client)];
        let peak = key
            .take()
            .map(|k| pool.take(k).expect("live key"))
            .unwrap_or(0)
            .max(value);
        *key = Some(pool.put(peak).expect("two client slots"));
        peak
    }
}
