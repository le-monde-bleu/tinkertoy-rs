pub fn decide(previous: &mut u8, packet: u32) -> u32 {
    let alarm = *previous >= 30 && (packet as u8) < 30;
    *previous = packet as u8;
    (packet & !255) | 0xa0 | alarm as u32
}
pub fn emit(result: u32, serial: u8, mut send: impl FnMut(u8)) {
    assert!((result >> 8) as u8 == serial);
    send(result as u8);
    send(serial);
    #[cfg(feature = "stats")]
    send((result >> 16) as u8);
}
