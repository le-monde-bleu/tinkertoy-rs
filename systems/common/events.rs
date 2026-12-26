//! Handler slots are local identifiers, never code or stack addresses.
#![forbid(unsafe_code)]
use crate::{idle, Schedule};
#[cfg(actuator)]
use tinkertoy_rs::app::{Actuator, ValvePort};
#[cfg(monitor)]
use tinkertoy_rs::app::{Monitor, SensorPort};
use tinkertoy_rs::{identity::Domain, runtime::Id, wire::*};
use tt_startup::{invoke, write, Action, Context, Device, Handler, Policy, Trap, DEFAULT};
fn call(n: u8, a: u32, _: usize) -> u32 {
    invoke(n + 16, a)
}
fn emit(data: &[u8]) -> bool {
    write(data);
    true
}
fn finish() -> ! {
    call(2, 0, 0);
    unreachable!()
}
struct Port;
#[cfg(monitor)]
impl SensorPort for Port {
    fn level(&self) -> u32 {
        call(3, 0, 0)
    }
    fn post(&mut self, w: Watch) {
        call(1, if w == Watch::ForDry { 2 } else { 3 }, 0);
    }
    fn report(&mut self, w: Watch) -> bool {
        emit(&message(if w == Watch::ForDry { DRY } else { WET }, 0))
    }
    fn watch(&mut self, w: Watch) {
        call(0, if w == Watch::ForDry { 1 } else { 4 }, 0);
    }
}
#[cfg(actuator)]
impl ValvePort for Port {
    fn water(&self) -> u32 {
        call(3, 0, 0)
    }
    fn set(&mut self, open: bool) -> bool {
        call(if open { 6 } else { 7 }, 0, 0) != 0
    }
    fn alert(&mut self) {
        call(1, 2, 0);
    }
    fn acknowledge(&mut self) {
        emit(&message(ACK, 0));
    }
    fn empty(&mut self) {
        emit(&message(EMPTY, 0));
    }
}

#[cfg(monitor)]
fn handler(i: usize) -> Handler {
    use application::App;
    extern "C" fn dry() -> ! {
        App::notify(&mut Port, Watch::ForDry);
        finish()
    }
    extern "C" fn wet() -> ! {
        App::notify(&mut Port, Watch::ForWet);
        finish()
    }
    extern "C" fn read() -> ! {
        App::read(&mut Port, Watch::ForDry);
        finish()
    }
    extern "C" fn other() -> ! {
        App::read(&mut Port, Watch::ForWet);
        finish()
    }
    match i {
        1 => read,
        2 => dry,
        3 => wet,
        4 => other,
        _ => unreachable!(),
    }
}
#[cfg(actuator)]
fn handler(i: usize) -> Handler {
    use application::App;
    extern "C" fn open() -> ! {
        App::open(&mut Port);
        finish()
    }
    extern "C" fn alert() -> ! {
        App::alert(&mut Port);
        finish()
    }
    extern "C" fn close() -> ! {
        App::close(&mut Port);
        finish()
    }
    match i {
        1 => open,
        2 => alert,
        3 => close,
        _ => unreachable!(),
    }
}
#[cfg(thermal)]
fn handler(i: usize) -> Handler {
    extern "C" fn evaluate() -> ! {
        call(1, 2, 0);
        if application::overheated(call(3, 0, 0)) {
            call(1, 3, 0);
        }
        finish()
    }
    extern "C" fn data() -> ! {
        emit(&message(41, call(3, 0, 0)));
        finish()
    }
    extern "C" fn alarm() -> ! {
        emit(&message(42, call(3, 0, 0)));
        finish()
    }
    match i {
        1 => evaluate,
        2 => data,
        3 => alarm,
        _ => unreachable!(),
    }
}
fn entries() -> [usize; 4] {
    [5, 1, 2, 3]
}
#[cfg(any(feature = "fixed", thermal))]
type Table = tinkertoy_rs::identity::Fixed<fn() -> [usize; 4]>;
#[cfg(feature = "replace")]
type Table = tinkertoy_rs::identity::Editable;
#[cfg(not(any(any(feature = "fixed", thermal), feature = "replace")))]
type Table = tinkertoy_rs::events::Registry<4>;

pub(crate) struct State {
    pub(crate) domain: Domain<Schedule, Table>,
    pub(crate) level: u32,
    #[cfg(actuator)]
    pub(crate) gate: Gate,
    #[cfg(monitor)]
    ticks: u16,
    #[cfg(thermal)]
    pending: Option<u32>,
    buf: [u8; 8],
    pos: usize,
}
impl Policy<1> for State {
    const DIRECT: bool = true;
    const DEPTH: usize = if cfg!(monitor) { 3 } else { 1 };
    const RX: bool = true;
    const TIMER: bool = cfg!(monitor);
    const STACKS: [usize; 1] = [DEFAULT];
    fn greet(base: u32, send: fn(&[u8])) {
        send(&message(
            if cfg!(thermal) {
                15
            } else {
                cfg!(actuator) as u16
            },
            base,
        ))
    }
    fn main(_: Device) -> ! {
        idle()
    }
    fn handle(&mut self, c: Context, t: Trap, a: u32) -> Action {
        let mut result = 0;
        match t {
            Trap::Receive => return self.drain(c.read),
            #[cfg(monitor)]
            Trap::Tick
                if self.due(if cfg!(target_arch = "arm") { 5000 } else { 10 })
                    && !self.domain.busy(Id(1)) =>
            {
                return self.post(Id(1))
            }
            #[cfg(monitor)]
            Trap::Service(16) if matches!(a, 1 | 4) => {
                self.domain.register(Id(1), a as usize).unwrap()
            }
            Trap::Service(17) if (1..=3).contains(&a) => return self.post(Id(a as u8)),
            Trap::Service(18) => {
                let (_, sibling) = self.domain.complete().unwrap();
                // A single COM1 interrupt may cover several complete commands.
                // Drain again only when the cooperative queue has released the handler.
                #[cfg(any(actuator, thermal))]
                if sibling.is_none() {
                    #[cfg(thermal)]
                    if let Some(sample) = self.pending.take() {
                        self.level = sample;
                        let Action::Enter(next) = self.post(Id(1)) else {
                            unreachable!()
                        };
                        return Action::Return(Some(next));
                    }
                    if let Action::Enter(next) = self.drain(c.read) {
                        return Action::Return(Some(next));
                    }
                }
                return Action::Return(sibling.map(handler));
            }
            Trap::Service(19) => result = self.level,
            #[cfg(actuator)]
            Trap::Service(n @ (22 | 23)) => result = self.gate.set(n == 22) as u32,
            _ => result = u32::MAX,
        }
        Action::Run(0, result)
    }
    fn boot() -> Self {
        #[cfg(any(feature = "fixed", thermal))]
        let table: Table = tinkertoy_rs::identity::Fixed(entries);
        #[cfg(feature = "replace")]
        let table =
            tinkertoy_rs::identity::Editable(tinkertoy_rs::events::Registry::new(entries()));
        #[cfg(not(any(any(feature = "fixed", thermal), feature = "replace")))]
        let table = Table::new(entries());
        State {
            domain: Domain::bind(table),
            level: cfg!(actuator) as u32,
            #[cfg(actuator)]
            gate: Gate::default(),
            #[cfg(monitor)]
            ticks: 0,
            #[cfg(thermal)]
            pending: None,
            buf: [0; 8],
            pos: 0,
        }
    }
}
impl State {
    fn post(&mut self, id: Id) -> Action {
        match self.domain.try_post(id, 1) {
            Ok(Some(slot)) => Action::Enter(handler(slot)),
            Ok(None) => Action::Run(0, 0),
            Err(_) => Action::Run(0, u32::MAX),
        }
    }
    fn drain(&mut self, read: fn() -> Option<u8>) -> Action {
        while let Some(b) = read() {
            if let Some(id) = self.byte(b) {
                return self.post(id);
            }
        }
        Action::Run(0, 0)
    }
    pub(crate) fn byte(&mut self, b: u8) -> Option<Id> {
        self.buf[self.pos] = b;
        self.pos += 1;
        if self.pos < 8 {
            return None;
        }
        self.pos = 0;
        match decode(self.buf) {
            #[cfg(thermal)]
            Some((k, x)) => {
                if let Some(v) = application::sample(k, x) {
                    if !(1..=3).any(|i| self.domain.busy(Id(i))) {
                        self.level = v;
                        return Some(Id(1));
                    }
                    // The next request may arrive after TX, before finish().
                    // Preserve the live reading and admit one pending sample.
                    self.pending.get_or_insert(v);
                }
            }
            #[cfg(monitor)]
            Some((MOISTURE, v)) => self.level = v,
            #[cfg(actuator)]
            Some((WATER, v)) => self.level = v,
            #[cfg(actuator)]
            Some((DRY, _)) => return Some(Id(1)),
            #[cfg(actuator)]
            Some((WET, _)) => return Some(Id(3)),
            _ => {}
        }
        None
    }
    #[cfg(monitor)]
    pub(crate) fn due(&mut self, period: u16) -> bool {
        if self.ticks == period - 1 {
            self.ticks = 0;
            true
        } else {
            self.ticks += 1;
            false
        }
    }
}
