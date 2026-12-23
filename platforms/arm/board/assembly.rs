//! Board-specific bindings. Constructors can initialize private service state.
#![forbid(unsafe_code)]
use super::*;
#[cfg(route_fixed)]
pub(super) struct Table;
#[cfg(route_fixed)]
impl tinkertoy_rs::identity::Lookup for Table {
    fn lookup(&self, id: Id) -> Option<usize> {
        entries().get(id.0 as usize).copied()
    }
}
#[cfg(route_replace)]
pub(super) type Table = tinkertoy_rs::identity::Editable;
#[cfg(not(any(route_fixed, route_replace)))]
pub(super) type Table = Registry<4>;
#[cfg(app_thermal)]
pub(crate) fn make_gateway() -> Gateway {
    unreachable!()
}
#[cfg(not(app_thermal))]
pub(crate) fn make_gateway() -> Gateway {
    let tops = stack_tops();
    let threads = core::array::from_fn(|id| {
        let top = tops[id];
        let build = Chain(
            |mut t: Thread| {
                t.stack.save(top);
                Ok::<_, ()>(t)
            },
            |mut t: Thread| {
                t.stack.save(frame(
                    t.stack.sp(),
                    if id == 0 {
                        idle as usize
                    } else {
                        translator as usize
                    },
                ));
                Ok(t)
            },
        );
        build
            .init(Task {
                stack: Dedicated::default(),
                properties: (),
                io: Receive::default(),
            })
            .unwrap()
    });
    Gateway(Workers::new(threads))
}
pub(crate) fn entries() -> [usize; 4] {
    #[cfg(app_thermal)]
    return thermal::entries(idle as usize);
    #[cfg(not(app_thermal))]
    if ROLE == MONITOR {
        [idle as usize, reader as usize, dry as usize, wet as usize]
    } else {
        [idle as usize, open as usize, alert as usize, close as usize]
    }
}
pub(crate) fn make_device() -> Device {
    machine::require(stack_tops()[0] == machine::bottom() + super::super::STACK);
    Device {
        events: Domain::bind({
            #[cfg(route_fixed)]
            {
                Table
            }
            #[cfg(route_replace)]
            {
                tinkertoy_rs::identity::Editable(Registry::new(entries()))
            }
            #[cfg(not(any(route_fixed, route_replace)))]
            {
                Registry::new(entries())
            }
        }),
        ticks: 0,
        // In SVC test images let idle issue its self-test before the first dry report.
        level: if cfg!(route_test) && ROLE == MONITOR {
            40
        } else {
            ROLE as u32
        },
        gate: Gate::default(),
        buf: [0; 8],
        pos: 0,
    }
}
