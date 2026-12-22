//! The package selects the recipe. Board linker flags are supplied by tools/system_build.py.
fn main() {
    let name = std::env::var("CARGO_PKG_NAME").unwrap();
    let role = name.strip_prefix("image-").unwrap();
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
    println!("cargo:rustc-cfg={role}");
    if matches!(role, "monitor" | "actuator") {
        println!("cargo:rustc-cfg=event_image");
    }
    for feature in ["dynamic", "retained"] {
        if std::env::var_os(format!("CARGO_FEATURE_{}", feature.to_uppercase())).is_some() {
            println!("cargo:rustc-cfg={feature}");
        }
    }
}
