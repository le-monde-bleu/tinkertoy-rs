use super::{decide, Services, ACK, TAKE};

#[inline(never)]
pub fn worker(io: &mut dyn Services) -> ! {
    let mut previous = 30;
    let mut serial = 0u8;
    loop {
        let packet = io.invoke(TAKE, 0);
        serial = serial.wrapping_add(1);
        assert!((packet >> 8) as u8 == serial);
        let response = decide(&mut previous, packet);
        let saved = core::hint::black_box([response; 4]);
        let reply = io.invoke(ACK, response);
        // Executes on the next wake. The saved frame must carry this task's reply.
        assert!(core::hint::black_box(saved) == [reply; 4]);
    }
}

#[cfg(not(feature = "lifecycle"))]
impl super::Map {
    // No second ready set. The router projects this request's ready mask.
    pub fn schedule(&self, r: super::Request, c: &super::Context) -> usize {
        use super::Request::*;
        match r {
            Service(ACK) => c.peer().expect("owner ready"),
            #[cfg(not(any(feature = "coop", feature = "clock")))]
            Service(super::SUBMIT) => c.peer().expect("worker woken"),
            #[cfg(feature = "coop")]
            Service(super::YIELD) => c.peer().unwrap_or(c.caller()),
            #[cfg(feature = "clock")]
            Tick if c.caller() == 0 => c.peer().unwrap_or(0),
            _ => c.caller(),
        }
    }
}
