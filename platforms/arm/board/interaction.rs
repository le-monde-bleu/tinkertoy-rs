//! Stop-and-wait test peer. RX and SysTick are serialized with task SVCs.
#![forbid(unsafe_code)]
use super::{emit, machine, output};
use tinkertoy_rs::task::{Call, Frame, Mapper, Request};
#[path = "../../shared/session.rs"]
mod session;
pub(crate) use session::State;
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        match r {
            Request::Tick => self.advance(),
            Request::Receive => {
                while let Some(byte) = machine::read_byte() {
                    self.byte(byte)
                }
            }
            Request::Service(3) => f.reply(self.fetch()),
            Request::Service(4) => output(r, f),
            Request::Service(_) => f.reply(u32::MAX),
            Request::Unknown => {}
        }
        f as *mut Frame as usize
    }
}
pub(crate) extern "C" fn consumer() -> ! {
    #[cfg(app_sampler)]
    let (mut app, mut pool) = (application::App::default(), crate::Storage::default());
    #[cfg(app_sampler)]
    let mut delivery = tinkertoy_rs::interaction::Delivery::default();
    loop {
        #[cfg(app_sampler)]
        let result = delivery.poll(|| machine::service(3, [0; 3]), &mut app, &mut pool);
        #[cfg(not(app_sampler))]
        let result = match machine::service(3, [0; 3]) {
            0 => None,
            r => Some(r.to_le_bytes()),
        };
        if let Some(bytes) = result {
            assert!(emit(&core::hint::black_box(bytes)))
        }
        machine::wait();
    }
}
