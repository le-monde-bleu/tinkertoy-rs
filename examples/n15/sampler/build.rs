#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&["sampler", "app_sampler", "route_interaction"]);
}
