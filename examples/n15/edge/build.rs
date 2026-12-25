#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&[
        "edge",
        "app_edge",
        "route_interaction",
        #[cfg(not(feature = "one-client"))]
        "edge_dual",
        #[cfg(not(feature = "cooperative"))]
        "edge_preempt",
        #[cfg(feature = "shift")]
        "edge_shift",
        #[cfg(feature = "external")]
        "edge_external",
    ]);
}
