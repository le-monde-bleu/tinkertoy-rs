fn main() {
    for flag in [
        "monitor",
        "actuator",
        "gateway",
        "lifecycle",
        "event_image",
        "dynamic",
        "retained",
    ] {
        println!("cargo:rustc-check-cfg=cfg({flag})");
    }
    println!("cargo:rustc-cfg=event_image");
}
