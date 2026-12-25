#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&[
        "monitor",
        #[cfg(feature = "replace")]
        "route_replace",
    ]);
}
