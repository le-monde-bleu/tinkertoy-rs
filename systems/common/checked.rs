#[path="build.rs"]
mod board;
fn main() {
    board::main();
    contract_check::build();
}
