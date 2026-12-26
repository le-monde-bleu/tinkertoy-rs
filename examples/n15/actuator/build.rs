#[path = "../../../assembly/link.rs"]
mod link;
fn main() {
    link::main();
    println!(r#"cargo:rustc-check-cfg=cfg(feature,values("replace","fixed"))"#);
    for flag in ["monitor", "actuator", "thermal", "sampler", "edge"] {
        println!("cargo:rustc-check-cfg=cfg({flag})");
    }
    println!("cargo:rustc-cfg=actuator");
}
