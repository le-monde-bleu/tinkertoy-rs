#[path = "../link.rs"]
mod link;
fn main() {
    link::bind(&[
        "lifecycle",
        #[cfg(feature = "buddy-heap")]
        "heap_buddy",
    ]);
}
