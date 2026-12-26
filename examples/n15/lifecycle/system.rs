#[path = "../../../systems/lifecycle/src/app.rs"]
mod app;
#[cfg(feature = "bounded-sparse")]
#[path = "../../../components/bounded.rs"]
mod bounded;
type Driver = app::State;
const COUNT: usize = 4;
