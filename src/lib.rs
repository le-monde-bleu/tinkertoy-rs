#![no_std]
#![forbid(unsafe_code)]
// Standalone rustc probes compile the same source without Cargo.
#[cfg(not(feature = "public-api"))]
#[path = "interfaces/ports.rs"]
pub mod interfaces;
#[cfg(feature = "contracts")]
pub use tt_contracts::{request, transfer};
#[cfg(feature = "public-api")]
pub use tt_interfaces as interfaces;
#[path = "system/app.rs"]
pub mod app;
#[path = "tasks/attributes.rs"]
pub mod attributes;
#[path = "tasks/controller.rs"]
pub mod controller;
#[path = "scheduling/events.rs"]
pub mod events;
#[path = "storage/heap.rs"]
pub mod heap;
#[path = "contracts/identity.rs"]
pub mod identity;
#[path = "services/interaction.rs"]
pub mod interaction;
#[path = "system/kernel.rs"]
pub mod kernel;
#[path = "storage/memory.rs"]
pub mod memory;
#[path = "system/modules.rs"]
pub mod modules;
#[path = "storage/overlay.rs"]
pub mod overlay;
#[cfg(feature = "public-api")]
pub use tt_foundation::{grant, port, stacks};
#[cfg(not(feature = "public-api"))]
#[path = "foundation/grant.rs"]
pub mod grant;
#[path = "storage/placement.rs"]
pub mod placement;
#[cfg(not(feature = "public-api"))]
#[path = "foundation/stacks.rs"]
pub mod stacks;
// Direct rustc replay uses the same implementation without Cargo resolution.
#[cfg(not(feature = "public-api"))]
#[path = "foundation/port.rs"]
pub mod port;
#[path = "services/print.rs"]
pub mod print;
#[cfg(not(feature = "contracts"))]
#[path = "contracts/request.rs"]
pub mod request;
#[path = "system/runtime.rs"]
pub mod runtime;
#[path = "scheduling/scheduler.rs"]
pub mod scheduler;
#[path = "tasks/task.rs"]
pub mod task;
#[cfg(not(feature = "contracts"))]
#[path = "contracts/transfer.rs"]
pub mod transfer;
#[path = "services/wire.rs"]
pub mod wire;
