#[path = "../link.rs"]
mod link;
#[cfg(all(feature = "fixed", feature = "replace"))]
compile_error!("choose one registry");
fn main() {
    link::bind(&[
        "actuator",
        #[cfg(feature = "replace")]
        "route_replace",
        #[cfg(feature = "fixed")]
        "route_fixed",
    ]);
}
