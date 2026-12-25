#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&["thermal", "app_thermal", "route_fixed"]);
}
