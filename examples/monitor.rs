use tinkertoy_rs::monitor::*;
fn main() {
    println!("FIFO / cooperative");
    demo(&mut Baseline::new(), |event| println!("  {event:?}")).unwrap();
    println!("Priority / preempt on post");
    demo(&mut Monitor::new(), |event| println!("  {event:?}")).unwrap();
}
