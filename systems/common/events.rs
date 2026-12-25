//! One event table, one scheduling domain and one concrete application per image.
#![forbid(unsafe_code)]
#[cfg(target_arch = "arm")]
use crate::arm::board::{call, emit, idle};
#[cfg(target_arch = "x86")]
use crate::machine::{call, idle};
use crate::{
    assembly::{assemble, Assemble},
    system::System,
};
#[cfg(actuator)]
use tinkertoy_rs::app::{Actuator, ValvePort};
#[cfg(monitor)]
use tinkertoy_rs::app::{Monitor, SensorPort};
use tinkertoy_rs::{identity::Domain, runtime::Id, wire::*};
#[cfg(target_arch = "x86")]
fn finish() -> ! {
    call(2, 0, 0);
    crate::machine::fatal()
}
#[cfg(target_arch = "x86")]
fn emit(bytes: &[u8]) -> bool {
    crate::machine::emit(bytes);
    true
}

pub(crate) struct Events<A>(core::marker::PhantomData<A>);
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
        call(
            0,
            1,
            if w == Watch::ForDry {
                reader as usize
            } else {
                reader_wet as usize
            },
        );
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
type Schedule = tinkertoy_rs::runtime::Sensor;
#[cfg(actuator)]
type Schedule = tinkertoy_rs::runtime::Valve;
#[cfg(actuator)]
use Actuator as Required;
#[cfg(monitor)]
use Monitor as Required;

// Resolve the concrete app before exposing any addresses to the trusted port.
trait Bound {
    type App: Required;
}
impl<A: Required> Bound for Events<A> {
    type App = A;
}
type App = <System as Bound>::App;
#[cfg(monitor)]
pub(crate) extern "C" fn reader() {
    App::read(&mut Port, Watch::ForDry);
    #[cfg(target_arch = "x86")]
    finish()
}
#[cfg(monitor)]
pub(crate) extern "C" fn reader_wet() {
    App::read(&mut Port, Watch::ForWet);
    #[cfg(target_arch = "x86")]
    finish()
}
#[cfg(monitor)]
extern "C" fn dry() {
    App::notify(&mut Port, Watch::ForDry);
    #[cfg(target_arch = "x86")]
    finish()
}
#[cfg(monitor)]
extern "C" fn wet() {
    App::notify(&mut Port, Watch::ForWet);
    #[cfg(target_arch = "x86")]
    finish()
}
#[cfg(actuator)]
extern "C" fn open() {
    App::open(&mut Port);
    #[cfg(target_arch = "x86")]
    finish()
}
#[cfg(actuator)]
extern "C" fn close() {
    App::close(&mut Port);
    #[cfg(target_arch = "x86")]
    finish()
}
#[cfg(actuator)]
extern "C" fn alert() {
    App::alert(&mut Port);
    #[cfg(target_arch = "x86")]
    finish()
}

#[cfg(all(target_arch = "arm", not(route_fixed)))]
pub(crate) fn allowed(entry: usize) -> bool {
    #[cfg(monitor)]
    {
        entry == reader as usize
            || entry == reader_wet as usize
            || entry == dry as usize
            || entry == wet as usize
    }
    #[cfg(actuator)]
    {
        entry == open as usize || entry == alert as usize || entry == close as usize
    }
}
pub(crate) fn entries() -> [usize; 4] {
    #[cfg(monitor)]
    {
        [idle as usize, reader as usize, dry as usize, wet as usize]
    }
    #[cfg(actuator)]
    {
        [idle as usize, open as usize, alert as usize, close as usize]
    }
}

#[cfg(route_fixed)]
type Table = tinkertoy_rs::identity::Fixed<fn() -> [usize; 4]>;
#[cfg(route_replace)]
type Table = tinkertoy_rs::identity::Editable;
#[cfg(not(any(route_fixed, route_replace)))]
type Table = tinkertoy_rs::events::Registry<4>;

pub(crate) struct State {
    pub(crate) domain: Domain<Schedule, Table>,
    pub(crate) level: u32,
    #[cfg(actuator)]
    pub(crate) gate: Gate,
    #[cfg(monitor)]
    ticks: u16,
    buf: [u8; 8],
    pos: usize,
}
impl Assemble for System {
    type Product = State;
    #[inline(always)]
    fn assemble() -> State {
        #[cfg(route_fixed)]
        let table: Table = tinkertoy_rs::identity::Fixed(entries);
        #[cfg(route_replace)]
        let table =
            tinkertoy_rs::identity::Editable(tinkertoy_rs::events::Registry::new(entries()));
        #[cfg(not(any(route_fixed, route_replace)))]
        let table = Table::new(entries());
        State {
            domain: Domain::bind(table),
            level: cfg!(actuator) as u32,
            #[cfg(actuator)]
            gate: Gate::default(),
            #[cfg(monitor)]
            ticks: 0,
            buf: [0; 8],
            pos: 0,
        }
    }
}
impl State {
    #[inline(always)]
    pub(crate) fn create() -> Self {
        assemble::<System>()
    }
    pub(crate) fn byte(&mut self, b: u8) -> Option<Id> {
        self.buf[self.pos] = b;
        self.pos += 1;
        if self.pos < 8 {
            return None;
        }
        self.pos = 0;
        match decode(self.buf) {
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
