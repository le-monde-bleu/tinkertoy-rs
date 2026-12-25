#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&["gateway", "app_gateway"]);
}
