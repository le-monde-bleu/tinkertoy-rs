"""Fail a second start method and a physically incomplete board kit."""

from external import P, install, package, targets, tempfile, cargo, save, shutil

assert __debug__
results = {}
with tempfile.TemporaryDirectory(prefix="tt-missing-", dir=P.home()) as directory:
    d = P(directory)
    kit = d / "kit"
    install(kit)
    p = d / "sample"
    package(p, kit, "flood")
    lib = p / "application/src/lib.rs"
    lib.write_text(
        lib.read_text().replace(
            "    const TIMER:",
            "    fn start(_: impl Console) -> ! { loop {} }\n    const TIMER:",
        )
    )
    partial = d / "partial"
    shutil.copytree(kit, partial, ignore=shutil.ignore_patterns("*.ld"))
    q = d / "incomplete"
    package(q, partial, "drought")
    for a, t in targets.items():
        opts = ["build", "--release", "--frozen", "--target", t]
        results[a + "-start"] = cargo(p, *opts, reason="E0201")
        results[a + "-linker"] = cargo(q, *opts, reason="missing linker script")
save("boundary.json", results)
