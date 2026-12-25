#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&["pipeline"]);
}
