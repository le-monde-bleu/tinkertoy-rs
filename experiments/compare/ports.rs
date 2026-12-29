#[path="../systems/irrigation/src/protocol.rs"] mod protocol;
#[path="../apps/gateway/src/lib.rs"] mod gateway;
#[path="../apps/monitor/src/lib.rs"] mod monitor;
#[path="../apps/actuator/src/lib.rs"] mod actuator;
use protocol::*;
use monitor::Watch;
use gateway::handle as translate;
struct Port;
fn watch() -> Watch {
    if FLAG.load(SeqCst) { Watch::ForWet } else { Watch::ForDry }
}
impl monitor::SensorPort for Port {
    fn level(&self)->u32 { LEVEL.load(SeqCst) }
    fn post(&mut self,w:Watch) { wake(if w==Watch::ForDry {2} else {3}) }
    fn report(&mut self,w:Watch)->bool {
        send(&message(if w==Watch::ForDry {DRY} else {WET},0));
        true
    }
    fn watch(&mut self,w:Watch) { FLAG.store(w==Watch::ForWet,SeqCst) }
}
impl actuator::ValvePort for Port {
    fn water(&self)->u32 { LEVEL.load(SeqCst) }
    fn set(&mut self,b:bool)->bool { FLAG.swap(b,SeqCst)!=b }
    fn alert(&mut self) { wake(2) }
    fn acknowledge(&mut self) { send(&message(ACK,0)) }
    fn empty(&mut self) { send(&message(EMPTY,0)) }
}
