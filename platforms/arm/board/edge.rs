#![forbid(unsafe_code)]
use super::{applications::call, emit, frame, machine::read_byte, output};
use tinkertoy_rs::task::{Call, Frame, Mapper, Request};
#[path = "../../shared/edge.rs"]
mod common;
pub(crate) use common::{run, State};
fn start_peer() {}
impl Mapper<Frame> for State {
    type Next = usize;
    fn route(&mut self, r: Request, f: &mut Frame) -> usize {
        let sp = f as *mut Frame as usize;
        match r {
            Request::Receive => return self.receive(sp),
            Request::Service(4) => output(r, f),
            Request::Service(code) => {
                return self.route_call(sp, code as u32, f.args[1] as usize, |n| f.reply(n))
            }
            _ => {}
        }
        sp
    }
}
